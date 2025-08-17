from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_groq import ChatGroq

import os
from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()

groq_api = os.getenv('GROQ_API_KEY')

llm = ChatGroq(model='llama-3.3-70b-versatile',
               api_key=groq_api)

parser = StrOutputParser()

# ---------- Structured Outputs

class IntentSchema(BaseModel):
    summarize : str = Field(description='''You have to summarize and refine this given request by user. Refine it so 
        that a person who knows about MySQL can understand the request made by user.''')
    command : str = Field(description='''You have to analyze user request for SQL Query and classify whether the user 
        request falls into
            DDL – Data Definition Language
            DQL – Data Query Language
            DML – Data Manipulation Language
            DCL – Data Control Language
            TCL - Transaction Control Language.''')
    operation : str = Field(description='''You have to analyze user request for SQL Query and classify whether the user 
        request falls into which operation(create, retrieve, update, delete).''')


# ---------- Create Chains for Workflows

def chain_for_intent_classifier():
    prompt = PromptTemplate(
        template = '''
        You have to analyze the request made by user based on some topics.
        - Summarize the request
        - Return whether the request made by user is a 
            DDL – Data Definition Language
            DQL – Data Query Language
            DML – Data Manipulation Language
            DCL – Data Control Language
            TCL - Transaction Control Language.
        - Return which operation is being requested to perform (Create, Retrieve, Update or Delete)
        
        Example:
        
        user question : i want to know about sales in each month.
        
        summarize : user is requesting for sales data of each month.
        command : Data Query Language(DQL)
        operation : retrieve
        
        Here is the text do the same analysis for this user request
        user question : {question}
        ''',
        input_variables = ['question']
    )
    structured_output = llm.with_structured_output(IntentSchema)
    chain = prompt | structured_output
    return chain


def chain_to_generate_sql_query():
    prompt = PromptTemplate(
        template = '''
        You are an expert in running MySQL queries. Use the concept of joins, aggregation functions, group by, order by,
        having by, CTEs to generate optimized MySQL query to fulfill user's request.
        
        User's Request : {question}
        
        Use this meta data about database to get information about database : {metadata}

        Here is the feedback from user based on previous query : {feedback}

        Return optimized query ONLY no other text.
        ''',
        input_variables = ['question', 'metadata', 'feedback']
    )
    chain = prompt | llm | parser
    return chain


# chain to optimize sql query using previous errors and current query
def chain_to_optimize_query():
    prompt = PromptTemplate(
        template = '''
            You are a SQL Database engineer, your job is to optimize SQL query to reduce time and memory if possible.
            Follow some rules:
            
            1. Use SELECT Only What You Need
            example : select * from orders; [wrong]
                      select order_id, total_amount from orders; [right]
            
            2. Use WHERE early to filter data
            example : select ... from table1 t1 join table t2
                      on t1.id = t2.id [wrong]
                      
                      select ... 
                      from (select * from table where status = 'active') t1
                      join table2 t2 on t1.id = t2.id [right]
            
            3. Use EXPLAIN/EXPLAIN ANALYZE
            example : EXPLAIN select * from orders where total_amount > 5000;
            
            4. Use JOIN Carefully
                - Use Inner Join when you only want matched data (faster)
                - Use Left Join only when you need.
                - Always join on indexed columns.
            
            5. Use Proper Indexing
                - When to use indexing?
                    * Columns in WHERE, JOIN, or ORDER BY
                    * Frequently accessed keys
                - Indexing improves performance for filtering, joining, sorting and grouping.
            
            6. Avoid complex calculations inside loops or filters
            
            7. Avoid using DISTINCT and GROUP BY unnecessarily.
            
            8. Use LIMIT 20 for the number of rows returned for safety querying.(Important)
            
            9. Partition Large Tables
            
            Here is the unoptimized query : {query}
            If there are some errors consider solving them.
            Error : {error}
                  
            Return optimized query ONLY no other text.    
         ''',
        input_variables = ['query', 'error']
    )
    chain = prompt | llm | parser
    return chain

