import { useEffect, useRef, useState } from 'react';
import { useProjectStore } from '@/stores/projectStore';
import { projectsApi } from '@/api/projects';
import { githubApi } from '@/api/github';
import { toast } from 'sonner';

export const useWebSocket = (projectId: number | null) => {
  const socketRef = useRef<WebSocket | null>(null);
  const [status, setStatus] = useState<'CONNECTING' | 'OPEN' | 'CLOSED'>('CLOSED');
  const reconnectTimeoutRef = useRef<number | null>(null);
  const reconnectDelayRef = useRef<number>(1000); // Start reconnect delay at 1s
  const heartbeatIntervalRef = useRef<number | null>(null);

  const {
    addIdea,
    updateIdeaVote,
    updateNotes,
    addActivity,
    setActiveUsers,
    setProject,
    setSyncStatus,
  } = useProjectStore();

  useEffect(() => {
    if (projectId === null) {
      disconnect();
      return;
    }

    connect();

    return () => {
      disconnect();
    };
  }, [projectId]);

  const connect = () => {
    if (projectId === null) return;
    
    disconnect();
    setStatus('CONNECTING');

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    // Use localhost:8000 for local dev if window.location.port is Vite's port (5173)
    const host = window.location.port === '5173' ? 'localhost:8000' : window.location.host;
    const wsUrl = `${protocol}//${host}/ws/projects/${projectId}`;

    try {
      const socket = new WebSocket(wsUrl);
      socketRef.current = socket;

      socket.onopen = () => {
        logger("WebSocket connection established");
        setStatus('OPEN');
        reconnectDelayRef.current = 1000; // Reset reconnect delay on success
        startHeartbeat();
      };

      socket.onclose = (event) => {
        logger(`WebSocket connection closed: ${event.code} ${event.reason}`);
        setStatus('CLOSED');
        stopHeartbeat();
        
        // Don't reconnect on explicit close codes (e.g. auth failure or normal closure)
        if (event.code !== 4001 && event.code !== 4003 && event.code !== 4004) {
          triggerReconnect();
        } else {
          toast.error(`Sync disconnected: ${event.reason}`);
        }
      };

      socket.onerror = (error) => {
        logger("WebSocket error observed", error);
        // let onclose handle reconnect
      };

      socket.onmessage = (messageEvent) => {
        try {
          const event = JSON.parse(messageEvent.data);
          handleWebSocketMessage(event);
        } catch (e) {
          logger("Error parsing WebSocket message data", e);
        }
      };
    } catch (e) {
      logger("Failed to create WebSocket instance", e);
      setStatus('CLOSED');
      triggerReconnect();
    }
  };

  const disconnect = () => {
    stopHeartbeat();
    if (reconnectTimeoutRef.current) {
      window.clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
    }
    if (socketRef.current) {
      socketRef.current.close();
      socketRef.current = null;
    }
    setStatus('CLOSED');
  };

  const triggerReconnect = () => {
    if (reconnectTimeoutRef.current) return;
    
    const delay = reconnectDelayRef.current;
    logger(`Scheduling reconnect in ${delay}ms`);
    
    reconnectTimeoutRef.current = window.setTimeout(() => {
      reconnectTimeoutRef.current = null;
      // Exponential backoff
      reconnectDelayRef.current = Math.min(reconnectDelayRef.current * 2, 30000);
      connect();
    }, delay);
  };

  const startHeartbeat = () => {
    stopHeartbeat();
    heartbeatIntervalRef.current = window.setInterval(() => {
      if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
        socketRef.current.send(JSON.stringify({ type: 'ping' }));
      }
    }, 30000); // Ping every 30s
  };

  const stopHeartbeat = () => {
    if (heartbeatIntervalRef.current) {
      window.clearInterval(heartbeatIntervalRef.current);
      heartbeatIntervalRef.current = null;
    }
  };

  const handleWebSocketMessage = (event: any) => {
    const { type, payload } = event;
    
    switch (type) {
      case 'presence_join':
      case 'presence_leave':
        if (payload.present_users) {
          setActiveUsers(payload.present_users);
        }
        break;

      case 'task_created':
        if (payload.task_id) {
          // Refetch task list to get the complete new task schema mapping
          projectsApi.listTasks(projectId!).then(setTasks);
        }
        break;
        
      case 'task_moved':
      case 'task_assigned':
        if (payload.task_id) {
          // Refetch to reflect latest task schema mapping
          projectsApi.listTasks(projectId!).then(setTasks);
        }
        break;
        
      case 'tasks_reordered':
        // Refetch full task list to get the exact order from DB
        projectsApi.listTasks(projectId!).then(setTasks);
        break;
        
      case 'idea_created':
        if (payload.idea) {
          addIdea(payload.idea);
        } else {
          projectsApi.listIdeas(projectId!).then(setIdeas);
        }
        break;
        
      case 'idea_voted':
        if (payload.idea_id) {
          updateIdeaVote(payload.idea_id, payload.user_id, payload.vote, payload.vote_score);
        }
        break;
        
      case 'idea_status_changed':
        projectsApi.listIdeas(projectId!).then(setIdeas);
        // Accepting idea changes project description, refetch project
        projectsApi.getProject(projectId!).then(setProject);
        break;
        
      case 'notes_updated':
        if (payload.new_version_id) {
          // Refetch notes to avoid version drift
          projectsApi.getNotes(projectId!).then((note) => {
            updateNotes(note.content, note.version, note.edited_by_display_name);
          });
        }
        break;
        
      case 'project_status_changed':
        // Update project details
        projectsApi.getProject(projectId!).then(setProject);
        break;
        
      case 'github_push':
      case 'github_pr':
      case 'github_issue':
      case 'github_refreshed':
        // Refresh github link summaries
        githubApi.getRepoSyncStatus(projectId!).then(setSyncStatus);
        // Refresh task board since references might have resolved tasks
        projectsApi.listTasks(projectId!).then(setTasks);
        break;
        
      case 'github_unlinked':
        setSyncStatus(null);
        break;

      default:
        break;
    }

    // Add activity log to timeline for relevant activity categories
    if (payload.summary) {
      addActivity({
        id: payload.activity_id || Date.now(),
        project_id: projectId!,
        activity_type: type,
        actor_user_id: event.actor_user_id,
        actor_display_name: payload.actor_display_name,
        summary: payload.summary,
        metadata: payload,
        created_at: event.timestamp || new Date().toISOString(),
      });
    }
  };

  const logger = (msg: string, ...args: any[]) => {
    console.log(`[SyncService] ${msg}`, ...args);
  };

  const setTasks = (tasks: any) => {
    useProjectStore.getState().setTasks(tasks);
  };
  
  const setIdeas = (ideas: any) => {
    useProjectStore.getState().setIdeas(ideas);
  };

  return {
    status,
    isConnected: status === 'OPEN',
  };
};
