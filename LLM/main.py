# import LLM
import httpClient





# start http client
if __name__ == "__main__":
    import uvicorn
    # Run the server on localhost port 8000
    uvicorn.run(httpClient.app, host="127.0.0.1", port=8000)