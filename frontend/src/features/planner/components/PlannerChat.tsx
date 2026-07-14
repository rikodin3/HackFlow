import React from 'react';
import ReactMarkdown from 'react-markdown';
import { usePlannerStore } from '@/stores/plannerStore';
import { Send, Loader2, Bot, User, AlertOctagon } from 'lucide-react';
import { cn } from '@/lib/cn';
import { projectsApi } from '@/api/projects';
import { toast } from 'sonner';
import { Card } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';

interface Message {
  role: 'user' | 'assistant';
  content: string;
  error?: boolean;
  violations?: string[];
}

export const PlannerChat: React.FC = () => {
  const { activeProject, chatSessionId } = usePlannerStore();
  const [messages, setMessages] = React.useState<Message[]>([
    {
      role: 'assistant',
      content:
        'Hello! I am your **HackFlow AI Copilot**. I have access to your hackathon rules, time limitations, developer skills, and task graph in real-time.\n\nAsk me anything! I will watch for scope creep and rule violations.',
    },
  ]);

  const [inputValue, setInputValue] = React.useState('');
  const [loading, setLoading] = React.useState(false);
  const messagesEndRef = React.useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom of chat
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  React.useEffect(() => {
    scrollToBottom();
  }, [messages, loading]);

  const handleSend = async () => {
    const text = inputValue.trim();
    if (!text) return;
    if (!activeProject) {
      toast.error('Please select a project workspace first.');
      return;
    }

    // Add user message
    const userMsg: Message = { role: 'user', content: text };
    setMessages((prev) => [...prev, userMsg]);
    setInputValue('');
    setLoading(true);

    try {
      const res = await projectsApi.sendCopilotMessage(activeProject.id, chatSessionId, text);
      const aiMsg: Message = {
        role: 'assistant',
        content: res.response,
        violations: res.violations_detected || [],
      };
      setMessages((prev) => [...prev, aiMsg]);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: `AI Copilot consultation failed: ${err.message || 'Server error'}`,
          error: true,
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <Card glass padding="none" className="shadow-lg h-[480px] flex flex-col justify-between overflow-hidden select-none">
      
      {/* Header */}
      <div className="p-4 border-b border-hf-border/40 bg-hf-bg-tertiary/40 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Bot className="h-4.5 w-4.5 text-hf-accent-end animate-pulse" />
          <h4 className="text-xs font-bold text-hf-text-primary tracking-tight">
            Context-Aware AI Copilot
          </h4>
        </div>
        <span className="text-[9px] font-extrabold text-hf-success uppercase tracking-wider bg-hf-success/15 border border-hf-success/25 px-2 py-0.5 rounded-full">
          Active context
        </span>
      </div>

      {/* Message Area */}
      <div className="flex-1 overflow-y-auto p-4 flex flex-col gap-4">
        {messages.map((msg, i) => {
          const isAssistant = msg.role === 'assistant';
          const hasViolations = msg.violations && msg.violations.length > 0;
          return (
            <div
              key={i}
              className={cn(
                'flex gap-3 max-w-[85%] animate-in fade-in slide-in-from-bottom-2 duration-200',
                isAssistant ? 'self-start' : 'self-end flex-row-reverse'
              )}
            >
              <div className={cn(
                'h-7 w-7 rounded-full border flex items-center justify-center shrink-0 shadow-sm',
                isAssistant
                  ? 'bg-hf-accent-start/15 border-hf-accent-start/20 text-hf-accent-end'
                  : 'bg-hf-bg-tertiary border-hf-border text-hf-text-secondary'
              )}>
                {isAssistant ? <Bot className="h-3.5 w-3.5" /> : <User className="h-3.5 w-3.5" />}
              </div>

              <div className="flex flex-col gap-2">
                <div className={cn(
                  'rounded-2xl p-3 text-xs leading-relaxed border shadow-sm font-medium',
                  isAssistant
                    ? msg.error
                      ? 'bg-hf-error/5 border-hf-error/15 text-hf-error'
                      : 'bg-hf-bg-tertiary/40 border-hf-border text-hf-text-primary'
                    : 'bg-hf-accent-start/10 border-hf-accent-start/20 text-hf-text-primary'
                )}>
                  <div className="markdown-chat font-semibold whitespace-pre-wrap">
                    <ReactMarkdown>{msg.content}</ReactMarkdown>
                  </div>
                </div>

                {/* Highlight Violations explicitly */}
                {hasViolations && (
                  <div className="p-2.5 rounded-xl border border-hf-error/20 bg-hf-error/5 text-[10px] text-hf-error font-semibold flex items-start gap-1.5 leading-normal max-w-sm">
                    <AlertOctagon className="h-3.5 w-3.5 shrink-0 mt-0.5" />
                    <div className="flex flex-col">
                      <span className="font-extrabold uppercase text-[8px] tracking-wider mb-0.5">Scope / Rules violations:</span>
                      {msg.violations?.map((v, idx) => <span key={idx}>&bull; {v}</span>)}
                    </div>
                  </div>
                )}
              </div>
            </div>
          );
        })}

        {loading && (
          <div className="flex gap-3 self-start max-w-[85%] items-center text-hf-text-tertiary animate-pulse text-xs">
            <div className="h-7 w-7 rounded-full bg-hf-accent-start/15 border border-hf-accent-start/20 flex items-center justify-center text-hf-accent-end shrink-0">
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            </div>
            <span>Copilot is formulating advice...</span>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input Row */}
      <div className="p-4 border-t border-hf-border/40 bg-hf-bg-tertiary/20 flex gap-2">
        <input
          type="text"
          placeholder="Ask about judging weights, rules, task shifts..."
          value={inputValue}
          onChange={(e) => setInputValue(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') handleSend();
          }}
          disabled={loading || !activeProject}
          className="flex-1 bg-hf-bg-tertiary/40 border border-hf-border text-xs text-hf-text-primary rounded-xl py-2.5 px-3.5 outline-none focus:border-hf-accent-start/50 transition-all duration-200 disabled:opacity-50"
        />
        <Button
          type="button"
          onClick={handleSend}
          disabled={loading || !inputValue.trim() || !activeProject}
          size="sm"
          className="rounded-xl px-3"
        >
          <Send className="h-4 w-4" />
        </Button>
      </div>

    </Card>
  );
};
