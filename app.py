from main import create_workflow
import asyncio

async def main():
    graph = await create_workflow()  # Await if create_workflow is async
    workflow = graph.compile()           # Compile the graph
    await workflow.ainvoke({})          # Pass an initial state (empty dict or MainState as needed)

if __name__ == "__main__":
    asyncio.run(main())