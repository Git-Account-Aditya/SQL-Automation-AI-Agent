# files imports
from Nodes.Workflow_Nodes.nodes import *

# libraries imports
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages

from dotenv import load_dotenv


async def get_user_input():
    user_input = input("Enter your query: ")
    state = MainState(question=user_input)
    return state


async def error_in_execution(state: MainState) -> Literal['optimise_query', 'show_results_']:
    if state.error is not None and state.error == {
            'status_code': '4',
            'description': 'Failed during SQL execution.'
        }:
        return "optimise_query"
    else:
        return "show_results_"

async def get_feedback_conditional_edge(state: MainState) -> Literal['generate_query', 'END']:
    if state.feedback is not None or state.new_question is not None:
        return "generate_query"
    else:
        return 'END'
    
async def create_workflow():
    # state = MainState()

    async def get_user_input(state: MainState) -> MainState:
        user_input = input("Enter your query: ")
        state.question = user_input
        return state

    # create a state graph
    graph = StateGraph(MainState)

    # crate nodes
    graph.add_node("user_input", get_user_input)
    graph.add_node("classify_intent", classify_user_intent)
    graph.add_node("generate_query", generate_sql_query)
    graph.add_node("optimise_query", optimise_sql_query)
    graph.add_node("show_query_", show_query)
    graph.add_node("execute_query_", execute_query)
    graph.add_node("show_results_", show_results)
    graph.add_node("get_feedback_", get_feedback)

    # add edges
    graph.add_edge(START, "user_input")
    graph.add_edge("user_input", "classify_intent")
    graph.add_edge("classify_intent", "generate_query")
    graph.add_edge("generate_query", "optimise_query")
    graph.add_edge("optimise_query", "show_query_")
    graph.add_edge("show_query_", "execute_query_")
    graph.add_edge("execute_query_", "show_results_")
    graph.add_edge("execute_query_", "optimise_query")
    graph.add_edge("show_results_", "get_feedback_")
    graph.add_edge("get_feedback_", "generate_query")
    graph.add_edge("get_feedback_", END)

    # add loops/conditional edges
    graph.add_conditional_edges(
        'execute_query_',
        error_in_execution,
        {
            "optimise_query": "optimise_query",
            "show_results_": "show_results_"
        }
    )

    graph.add_conditional_edges(
        'get_feedback_',
        get_feedback_conditional_edge,
        {
            "generate_query": "generate_query",
            'END': END
        }
    )

    return graph





