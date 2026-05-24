import argparse
import logging
from typing import Optional
from src.settings import Settings
from src.assistant.ingestion import KnowledgeBase
from src.assistant.agents import HackathonInfoAgent, IdeaRefinementAgent, ArchitectureAgent, QueryRouter
from langchain_groq import ChatGroq

# Configure Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("HackathonAssistant")

class HackathonAssistant:
    def __init__(self, config: Settings, enable_web_search: bool = True, web_search_max_results: int = 3):
        self.config = config
        self.enable_web_search = enable_web_search
        self.web_search_max_results = web_search_max_results
        
        # Initialize Groq LLMs
        self.llm_heavyweight = ChatGroq(
            model=config.MODEL_HEAVYWEIGHT,
            temperature=0.3,
            api_key=config.GROQ_API_KEY
        )
        
        self.llm_lightweight = ChatGroq(
            model=config.MODEL_LIGHTWEIGHT,
            temperature=0.1, 
            api_key=config.GROQ_API_KEY
        )
        
        # Initialize Knowledge Base
        self.kb = KnowledgeBase(config)
        
        # Initialize Agents
        # Routing: Lightweight
        self.router = QueryRouter(self.llm_lightweight)
        
        # Info: Lightweight (Simple retrieval)
        self.info_agent = HackathonInfoAgent(self.llm_lightweight)
        
        # Idea Refinement: Heavyweight (Complex reasoning)
        self.idea_agent = IdeaRefinementAgent(self.llm_heavyweight)
        
        # Architecture: Heavyweight (Design and trade-offs)
        self.arch_agent = ArchitectureAgent(self.llm_heavyweight)

    def prepare(self, rebuild_all: bool = False, rebuild_hackathon: Optional[str] = None):
        """Loads or rebuilds the index based on the selected mode."""
        if rebuild_hackathon:
            print(f"Rebuilding index for hackathon: {rebuild_hackathon}")
            updated = self.kb.rebuild_index_for_hackathon(rebuild_hackathon)
            if updated:
                print("Index updated successfully.")
                return
            print("No matching hackathon found. Falling back to existing index.")

        if rebuild_all:
            print("Rebuilding index for all scraped hackathons...")
            built = self.kb.rebuild_index_all()
            if built:
                print("Index rebuilt successfully.")
                return

        index_loaded = self.kb.load_index()
        if not index_loaded:
            print("No index found. Scraping and building new index...")
            built = self.kb.rebuild_index_all()
            if built:
                print("Index built successfully.")

    def process_query(self, query: str) -> str:
        route = self.router.route(query)

        needs_context = route in {"HACKATHON_INFO", "IDEA_REFINEMENT", "HYBRID"}
        context_docs = []

        if needs_context:
            k = 8 if route == "HACKATHON_INFO" else 10
            context_docs = self.kb.retrieve(query, k=k)

            if not context_docs and self.enable_web_search:
                context_docs = self.kb.search_web(
                    query,
                    max_results=self.web_search_max_results,
                )

            if not context_docs:
                return "Could not find relevant information in the knowledge base. Please try a different query."

        response = ""

        # 2. Agent Execution
        if route == "HACKATHON_INFO":
            response = self.info_agent.run(query, context_docs)
        
        elif route == "IDEA_REFINEMENT":
            response = self.idea_agent.run(query, context_docs)
        
        elif route == "TECH_STACK":
            response = self.arch_agent.run(query)
        
        elif route == "HYBRID":
            # For hybrid, we use heavyweight agents for quality
            info_part = self.info_agent.run(query, context_docs) 
            idea_part = self.idea_agent.run(query, context_docs) 
            arch_part = self.arch_agent.run(query) 
            response = f"--- INFO ---\n{info_part}\n\n--- IDEA FEEDBACK ---\n{idea_part}\n\n--- SUGGESTED ARCHITECTURE ---\n{arch_part}"
        
        else:
            response = "I'm not sure how to help with that."

        return response

def main():
    print("Initializing Hackathon Assistant...")

    parser = argparse.ArgumentParser(description="Hackathon Assistant")
    parser.add_argument(
        "--rebuild-index",
        action="store_true",
        help="Rebuild the FAISS index from all scraped hackathons in memory.",
    )
    parser.add_argument(
        "--rebuild-hackathon",
        type=str,
        help="Rebuild the FAISS index entries for a specific hackathon (name or URL).",
    )
    parser.add_argument(
        "--no-web-search",
        action="store_true",
        help="Disable web search fallback for info queries.",
    )
    parser.add_argument(
        "--web-search-results",
        type=int,
        default=3,
        help="Number of web search results to fetch for fallback context.",
    )
    args = parser.parse_args()

    config = Settings()
    assistant = HackathonAssistant(
        config,
        enable_web_search=not args.no_web_search,
        web_search_max_results=args.web_search_results,
    )
    
    try:
        assistant.prepare(
            rebuild_all=args.rebuild_index,
            rebuild_hackathon=args.rebuild_hackathon,
        )
        print("System Ready. Type 'exit' to quit.")
    except Exception as e:
        print(f"Initialization failed: {e}")
        return

    while True:
        user_input = input("\nUser: ")
        if user_input.lower() in ['exit', 'quit']:
            break
        
        if not user_input.strip():
            continue

        try:
            result = assistant.process_query(user_input)
            print(f"\nAssistant: {result}")
        except Exception as e:
            print(f"Error processing query: {e}")

if __name__ == "__main__":
    main()