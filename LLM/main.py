#import LLM
import httpClient

# Chatbot test
# Starting a new chat
# first_run = LLM.chat_with_ollama("NULL", "Hi, my name is Gemini!")
# print(first_run)
#
# # Continuing that same chat using the returned ID
# second_run = LLM.chat_with_ollama(first_run['chat_id'], "What is my name?")
# print(second_run['response'])



# start http client
if __name__ == "__main__":
    import uvicorn
    # Run the server on localhost port 8000
    uvicorn.run(httpClient.app, host="127.0.0.1", port=8000)