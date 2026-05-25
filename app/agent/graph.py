from langgraph.graph import END, StateGraph
from sqlalchemy.orm import Session

from app.agent.nodes import HealthAgentNodes
from app.agent.state import HealthAgentState


def build_health_agent_graph(db: Session):
    nodes = HealthAgentNodes(db)
    graph = StateGraph(HealthAgentState)

    graph.add_node("load_user_context", nodes.load_user_context)
    graph.add_node("load_memory", nodes.load_memory)
    graph.add_node("retrieve_health_knowledge", nodes.retrieve_health_knowledge)
    graph.add_node("apply_health_constraints", nodes.apply_health_constraints)
    graph.add_node("decide_tools", nodes.decide_tools)
    graph.add_node("exercise_management_agent", nodes.exercise_management_agent)
    graph.add_node("diet_advice_agent", nodes.diet_advice_agent)
    graph.add_node("build_response", nodes.build_response)

    graph.set_entry_point("load_user_context")
    graph.add_edge("load_user_context", "load_memory")
    graph.add_edge("load_memory", "retrieve_health_knowledge")
    graph.add_edge("retrieve_health_knowledge", "apply_health_constraints")
    graph.add_edge("apply_health_constraints", "decide_tools")
    graph.add_edge("decide_tools", "exercise_management_agent")
    graph.add_edge("exercise_management_agent", "diet_advice_agent")
    graph.add_edge("diet_advice_agent", "build_response")
    graph.add_edge("build_response", END)
    return graph.compile()
