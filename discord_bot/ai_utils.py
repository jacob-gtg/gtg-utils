import os
from openrouter import OpenRouter

def is_capitalist(message: str) -> float:
    with OpenRouter(api_key=os.environ["OPENROUTER_API_KEY"]) as client:
        res = client.alpha.decisions.create(
            model="perplexity/pplx-decider-flash-v1.3:free",
            state=f"Message: {message}",
            questions={
                "is_capitalist": {
                    "type": "noul",
                    "instructions": "Determine if the given message contains a pro-capitalism stance",
                    "criteria": {
                        "true": "The message contains a pro-capitalism stance",
                        "false": "The message has neutral or negative views towards capitalism",
                    },
                },
            },
        )

        return res.answers["is_capitalist"].noul

if __name__ == "__main__":
    prob = is_capitalist("Staten behöver ha mindre kontroll över ekonomin")
    print(prob)
