import logging
from src.assistant.config import Config
from src.assistant.ingestion import KnowledgeBase
from src.assistant.agents import HackathonInfoAgent, IdeaRefinementAgent, ArchitectureAgent, QueryRouter
from langchain_groq import ChatGroq

# Configure Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("HackathonAssistant")

class HackathonAssistant:
    def __init__(self, config: Config):
        self.config = config
        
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

    def prepare(self):
        """Loads index or builds it if missing."""
        index_loaded = self.kb.load_index()
        if not index_loaded:
            print("No index found. Scraping and building new index...")
            self.kb.load_memory_and_build_index()
            print("Index built successfully.")

    def process_query(self, query: str) -> str:
        # 1. Route first to determine k (number of docs to retrieve)
        route = self.router.route(query)
        
        # Retrieve MANY chunks since we're now doing proper numbered-section chunking
        # INFO queries: 8 chunks, OTHERS: 10 chunks
        k = 8 if route == "HACKATHON_INFO" else 10
        context_docs = self.kb.retrieve(query, k=k)
        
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

    config = Config()
    assistant = HackathonAssistant(config)
    
    try:
        assistant.prepare()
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