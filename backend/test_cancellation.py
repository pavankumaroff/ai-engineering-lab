# import asyncio


# async def generate_response():
#     try:
#         print("Generation started")

#         for i in range(1, 11):
#             await asyncio.sleep(1)
#             print(f"Generating chunk {i}")

#         print("Generation completed")

#     except Exception:
#         print("Something went wrong")

#     finally:
#         print("Cleaning up resources")


# async def main():
#     task = asyncio.create_task(generate_response())

#     await asyncio.sleep(3.5)

#     print("Cancelling generation")

#     task.cancel()

#     try:
#         await task

#     except asyncio.CancelledError:
#         print("Task cancelled successfully")


# asyncio.run(main())

import asyncio


async def generate_chunks():
    try:
        yield "First chunk"
        yield "Second chunk"
        yield "Third chunk"

    finally:
        print("Generator closed")


async def main():
    generator = generate_chunks()

    chunk = await anext(generator)

    print(chunk)

    await generator.aclose()


asyncio.run(main())
