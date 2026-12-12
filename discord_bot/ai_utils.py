import os
import json
import requests


def classify_message(msg: str):
    endpoint = "https://integrate.api.nvidia.com/v1/decisions"
    payload = {
        "model": "perplexity-ai/pplx-decider-v1.3",
        "state": f"Message: {msg}",
        "questions": {
            "factuality": {
                "type": "choice",
                "instructions": "How factual are the claims in the message?" + \
                                "How much does the claimed facts agree with the scientific thesis?",
                "criteria": {
                    "facts": "The message contains factually correct information.",
                    "opinion": "The message is purely an opinion",
                    "misinformation": "The message contains factually correct information.",
                }
            },

            "political_views": {
                "type": "score",
                "instructions": "Determine the political views of this message",
                "criteria": [
                    "The message contains a pro-capitalism stance, " +
                    "encourages accumulation of wealth, speaks negatively of leftist ideas, " +
                    "or suggest far-right ideas",

                    "The message is politically neutral or suggests centrist ideas",

                    "The message contains a pro-socialist stance, " +
                    "encourages distribution or nationalization of wealth, " +
                    "speaks negatively of right ideas, " +
                    "or suggest far-left ideas",

                ]
            },
        }
    }
    headers = {"Authorization": "Bearer " + os.environ["NVIDIA_API_KEY"]}
    response = requests.post(endpoint, headers=headers, json=payload, timeout=30)
    response.raise_for_status()
    response_json = response.json()
    fact_probabilities: dict[str, float] = response_json["answers"]["factuality"]["probabilities"]
    communism_score: int = round((response_json["answers"]["political_views"]["score"] - 1) * 100)

    def pb(x): return  ("#" * round(x * 18)) + (" " * (18 - round(x * 18))) + \
                   f" ({str(round(x * 100)).rjust(3)}%)"

    return_msg = f"""
    ```
    Sanning : {pb(fact_probabilities["facts"])}
    Åsikt   : {pb(fact_probabilities["opinion"])}
    Osanning: {pb(fact_probabilities["misinformation"])}

    Komunism-score: {str(communism_score)}
    -----------------------------------
    -100    -50      0       50     100
    Kapitalist    Neutral     Kommunist
    {" " * round((communism_score + 100) * 34 / 200)}↑
    ```"""

    # Ta bort indent
    return_msg = "\n".join([x[4:] for x in return_msg.splitlines()])
    return return_msg


if __name__ == "__main__":
    print(classify_message("Water consists of hydrogen and helium"))
