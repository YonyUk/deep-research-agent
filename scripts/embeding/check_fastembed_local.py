import asyncio
from deep_research_agent.infrastructure.embedding.fastembed_local import LocalDocumentEmbeder

async def main():
    texts = [
        "Hello world from python",
        "This is a test for fastembed",
        "With luck, this will be fine",
        "I hope so",
        "Let's do it"
    ]
    embeder = LocalDocumentEmbeder()
    vector = await embeder.embed(texts)
    print(f'Embedding result: {vector}')

if __name__ == "__main__":
    asyncio.run(main())