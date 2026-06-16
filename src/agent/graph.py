from langgraph.graph import StateGraph, END
from src.agent.state import AgentState
from src.agent.nodes import (
    perception_node,
    memory_node,
    reasoning_node,
    planning_node,
    action_node
)

def build_agent_graph():
    """Builds and compiles the 5-layer agent cognitive state machine."""
    # Create the state graph passing the AgentState schema
    workflow = StateGraph(AgentState)
    
    # Add nodes to the graph
    workflow.add_node("perception", perception_node)
    workflow.add_node("memory", memory_node)
    workflow.add_node("reasoning", reasoning_node)
    workflow.add_node("planning", planning_node)
    workflow.add_node("action", action_node)
    
    # Establish entry point and static linear path
    workflow.set_entry_point("perception")
    
    workflow.add_edge("perception", "memory")
    workflow.add_edge("memory", "reasoning")
    workflow.add_edge("reasoning", "planning")
    workflow.add_edge("planning", "action")
    workflow.add_edge("action", END)
    
    # Compile the graph
    return workflow.compile()
