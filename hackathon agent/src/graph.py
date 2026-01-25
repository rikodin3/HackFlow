"""Agent Graph Construction using LangGraph."""

from typing import Literal
from langgraph.graph import StateGraph, END
from src.state import AgentState
from src.nodes import scraper_node, memory_filter_node, reasoning_node, ranker_node, selection_explanation_node
def build_graph():
    """
    Constructs the StateGraph for the Hackathon Discovery Agent.
    """
    workflow = StateGraph(AgentState)

    # Add Nodes
    workflow.add_node("scraper", scraper_node)
    workflow.add_node("memory_filter", memory_filter_node)
    workflow.add_node("reasoning", reasoning_node)
    workflow.add_node("ranker", ranker_node)
    workflow.add_node("selection", selection_explanation_node)
    # Define Edges (The Flow)
    workflow.set_entry_point("scraper")
    
    # Linear flow for this specific agent
    workflow.add_edge("scraper", "memory_filter")
    workflow.add_edge("memory_filter", "reasoning")
    workflow.add_edge("reasoning", "ranker")
    workflow.add_edge("ranker", "selection")
    workflow.add_edge("selection", END)

    # Compile the graph
    # This creates the runnable "Agent"
    app = workflow.compile()
    return app