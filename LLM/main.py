import LLM
import httpClient

# Chatbot test
# # Starting a new chat
# first_run = LLM.chat_with_ollama("NULL", "Can you remember the number 2974 for me? Only respond with okay if you understand.")
# # print(first_run)
# print("first run response:")
# print(first_run['response'])
#
# # Continuing that same chat using the returned ID
# second_run = LLM.chat_with_ollama(first_run['chat_id'], "What was the number I asked you to remember? Only respond with the number")
# print("second run response:")
# print(second_run['response'])



# start http client
if __name__ == "__main__":
    import uvicorn
    # Run the server on localhost port 8000
    uvicorn.run(httpClient.app, host="127.0.0.1", port=8000)