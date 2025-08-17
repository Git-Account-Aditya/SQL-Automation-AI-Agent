# Utility to clean markdown code block markers from SQL
from ..DB_Connection_Nodes.util_functions import get_metadata, connect_with_db
from .llms import chain_for_intent_classifier, chain_to_generate_sql_query, chain_to_optimize_query

from typing import TypedDict, Literal, Optional, Any, List
from pydantic import BaseModel
from sqlalchemy import text


def clean_sql_query(query: str) -> str:
    lines = query.strip().splitlines()
    lines = [line for line in lines if not line.strip().startswith('```')]
    return "\n".join(lines).strip()


# --- Error Structure ---
class ErrorState(BaseModel):
    status_code: str
    description: str
    explanation: Optional[str] = None


# --- State Structure ---
class MainState(BaseModel):
    question: Optional[str] = None
    intent: Optional[dict] = None
    connected: bool = False
    conn: Optional[Any] = None
    metadata: Optional[dict] = None
    query: Optional[str] = None
    optimized_query: Optional[str] = None
    updated_query: Optional[str] = None
    error: Optional[ErrorState] = None
    fix_verified: bool = False
    user_order: Optional[Literal["accepted", "not accepted"]] = None
    result: Optional[str] = None
    feedback: Optional[dict] = None
    new_question: Optional[str] = None


# ---------- Nodes ----------

# Step 1 - classify user intent
async def classify_user_intent(state: MainState) -> MainState:
    question = state.question or ''
    chain = chain_for_intent_classifier()
    intent = await chain.ainvoke({'question': question})
    state.intent = intent.model_dump()
    return state


# Step 2 - generate SQL query
async def generate_sql_query(state: MainState, password = '', db_name = '', username='root', host='localhost', port=3306) -> MainState:   

    chain = chain_to_generate_sql_query()
    if state.new_question is not None:
        sql_query = await chain.ainvoke({'question': state.new_question, 'metadata': state.metadata, 'feedback': state.feedback})
    else:
        password = input('Enter your MySQL password: ').strip()
        db_name = input('Enter your MySQL database name: ').strip()

        engine, conn = connect_with_db(username=username, password=password, db_name=db_name, host=host, port=port)
        state.connected = True
        state.conn = conn

        metadata = get_metadata(engine)
        state.metadata = metadata
        sql_query = await chain.ainvoke({'question': state.question, 'metadata': metadata, 'feedback': state.feedback})

    state.query = sql_query

    return state


# Step 3 - optimize SQL query
async def optimise_sql_query(state: MainState) -> MainState:
    curr_query = state.query or ''
    curr_error = state.error.model_dump() if state.error else {}
    conn = state.conn

    if not curr_query:
        state.optimized_query = ''
        state.error = ErrorState(
            status_code='1',
            description='Empty query. Nothing to optimize.',
            explanation='Query string is empty or not initialized.'
        )
        return state

    try:
        chain = chain_to_optimize_query()
        optimized_query = await chain.ainvoke({'error': curr_error, 'query': curr_query})
        cleaned_query = clean_sql_query(optimized_query)
        state.optimized_query = cleaned_query

        # Try executing optimized query to check fix
        try:
            conn.execute(text(cleaned_query))
            try:
                conn.rollback()
            except Exception as rollback_error:
                print("Rollback failed:", rollback_error)
            state.error = ErrorState(
                status_code='0',
                description='',
                explanation=''
            )
            state.fix_verified = True

        except Exception as exec_error:
            try:
                conn.rollback()
            except Exception as rollback_error:
                print("Rollback failed:", rollback_error)
            state.error = ErrorState(
                status_code='2',
                description='Optimized query failed on execution.',
                explanation=str(exec_error)
            )
            state.fix_verified = False

    except Exception as e:
        try:
            conn.rollback()
        except Exception as rollback_error:
            print("Rollback failed:", rollback_error)

        state.optimized_query = ''
        state.error = ErrorState(
            status_code='3',
            description='Exception during optimization.',
            explanation=str(e)
        )
    return state


# Step 4 - show query
async def show_query(state: MainState) -> MainState:
    print("Optimized SQL Query:\n", state.optimized_query or 'No query generated.')
    return state


# Step 5 - execute query
async def execute_query(state: MainState) -> MainState:
    user_confirm = input("Do you want to execute the query? (y/n): ").strip().lower()
    query = clean_sql_query(state.optimized_query or '')

    conn = state.conn

    if user_confirm != 'y':
        state.user_order = 'not accepted'
        return state

    state.user_order = 'accepted'

    try:
        result = conn.execute(text(query))
        rows = result.fetchall()
        formatted_result = "\n".join([str(row) for row in rows])
        print(formatted_result)
        state.result = formatted_result

    except Exception as e:
        conn.rollback()
        print("Error during execution:", e)
        state.error = ErrorState(
            status_code='4',
            description='Failed during SQL execution.',
            explanation=str(e)
        )
    finally:
        conn.close()

    return state


# Step 6 - show results
async def show_results(state: MainState):
    print("Final SQL Query:\n", state.optimized_query or 'N/A')
    print("Execution Result:\n", state.result or 'No result')


# Step 7 - get user feedback
async def get_feedback(state: MainState) -> MainState:
    updated_query = input("Enter changes to current SQL query (or press enter to skip): ").strip()
    another_request = input("Do you want to make another request? (or press enter to skip): ").strip()

    if updated_query:
        state.feedback = updated_query
        print("Updated query stored.")
    elif another_request.lower() != 'none' and another_request:
        state.new_question = another_request
        print("New question received.")
    else:
        state.new_question = None
        print("No further action from user.")

    return state
