import logging
from typing import List
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough
from langchain_groq import ChatGroq

from .prompts import Prompts

logger = logging.getLogger("HackathonAssistant")

class HackathonInfoAgent:
    def __init__(self, llm):
        self.llm = llm
        self.chain = (
            {"context": RunnablePassthrough(), "input": RunnablePassthrough()}
            | ChatPromptTemplate.from_template(Prompts.INFO_SYSTEM)
            | self.llm
            | StrOutputParser()
        )

    def run(self, query: str, context_docs: List[Document]) -> str:
        context_text = "\n\n".join([d.page_content for d in context_docs])
        if not context_text:
            return "I could not find any relevant hackathon information in the knowledge base."
        return self.chain.invoke({"context": context_text, "input": query})

class IdeaRefinementAgent:
    def __init__(self, llm):
        self.llm = llm
        self.chain = (
            {"context": RunnablePassthrough(), "input": RunnablePassthrough()}
            | ChatPromptTemplate.from_template(Prompts.IDEA_SYSTEM)
            | self.llm
            | StrOutputParser()
        )

    def run(self, idea: str, context_docs: List[Document]) -> str:
        context_text = "\n\n".join([d.page_content for d in context_docs])
        return self.chain.invoke({"context": context_text, "input": idea})

class ArchitectureAgent:
    def __init__(self, llm):
        self.llm = llm
        self.chain = (
            ChatPromptTemplate.from_template(Prompts.ARCHITECTURE_SYSTEM)
            | self.llm
            | StrOutputParser()
        )

    def run(self, idea: str) -> str:
        return self.chain.invoke({"input": idea})

class QueryRouter:
    def __init__(self, llm_lightweight):
        self.llm = llm_lightweight
        self.chain = (
            ChatPromptTemplate.from_messages([("system", Prompts.ROUTER_SYSTEM), ("user", "{input}")])
            | self.llm
            | StrOutputParser()
        )

    def route(self, query: str) -> str:
        res = self.chain.invoke({"input": query}).strip()
        # Normalize
        if "INFO" in res: return "HACKATHON_INFO"
        if "REFINEMENT" in res: return "IDEA_REFINEMENT"
        if "STACK" in res: return "TECH_STACK"
        return "HYBRID"