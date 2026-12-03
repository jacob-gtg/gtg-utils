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
                    "instructions": "Determine the political views of the given message",
                    "criteria": {
                        "true": "The message contains a pro-capitalism stance, \
                        encourages accumulation of wealth, or suggest far-right ideas",
                        "false": "The message has neutral or negative views towards capitalism, \
                                 accumulation of wealth, or far-right ideas",
                    },
                },
            },
        )

        return res.answers["is_capitalist"].noul

if __name__ == "__main__":
    prob = is_capitalist("Staten behöver ha mindreS kontroll över ekonomin")
    print(prob)
