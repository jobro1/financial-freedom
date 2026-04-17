import LLM


def test_LLM():
    # Starting a new chat
    first_run = LLM.chat_with_ollama("NULL",
                                     "Can you remember the number 2974 for me? Only respond with the number if you understand.")
    print("first run response:")
    print(first_run['response'])

    # Continuing that same chat using the returned ID
    second_run = LLM.chat_with_ollama(first_run['chat_id'],
                                      "What was the number I asked you to remember? Only respond with the number")
    print("second run response:")
    print(second_run['response'])