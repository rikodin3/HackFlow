"""Agent Graph Construction using LangGraph."""

from langgraph.graph import StateGraph, END

from .state import AgentState
from .nodes import (
	scraper_node,
	memory_filter_node,
	reasoning_node,
	ranker_node,
	selection_explanation_node,
	load_memory_node,
)


def build_graph(mode: str = "full"):
	"""
	Constructs the StateGraph for the Hackathon Discovery Agent.
	"""
	workflow = StateGraph(AgentState)

	workflow.add_node("scraper", scraper_node)
	workflow.add_node("memory_filter", memory_filter_node)
	workflow.add_node("memory_loader", load_memory_node)
	workflow.add_node("reasoning", reasoning_node)
	workflow.add_node("ranker", ranker_node)
	workflow.add_node("selection", selection_explanation_node)

	if mode == "fetch":
		workflow.set_entry_point("scraper")
		workflow.add_edge("scraper", "memory_filter")
		workflow.add_edge("memory_filter", END)
	elif mode == "recommend":
		workflow.set_entry_point("memory_loader")
		workflow.add_edge("memory_loader", "reasoning")
		workflow.add_edge("reasoning", "ranker")
		workflow.add_edge("ranker", "selection")
		workflow.add_edge("selection", END)
	else:
		workflow.set_entry_point("scraper")
		workflow.add_edge("scraper", "memory_filter")
		workflow.add_edge("memory_filter", "reasoning")
		workflow.add_edge("reasoning", "ranker")
		workflow.add_edge("ranker", "selection")
		workflow.add_edge("selection", END)

	app = workflow.compile()
	return app
