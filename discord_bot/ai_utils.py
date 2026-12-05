import os
from openrouter import OpenRouter
from openrouter.components import DecisionsScoreAnswer


class ApiKey:
    def __init__(self, key: str):
        self.key = key
        self.last: int = 0

    def __call__(self, *args, **kwargs):
        return self._is_capitalist_(*args, **kwargs)

    def _is_capitalist_(self, message: str) -> float:
        with OpenRouter(api_key=self.key) as client:
            res = client.alpha.decisions.create(
                model="perplexity/pplx-decider-flash-v1.3:free",
                state=f"Message: {message}",
                questions={
                    "is_capitalist": {
                        "type": "score",
                        "instructions": "Determine the political views of the given message",
                        "criteria": [
                            "The message contains a pro-socialist stance, \
                            encourages distribution or nationalization of wealth, " +
                            "speaks negatively of right ideas, \
                             or suggest far-left ideas",
                            "The message is politically neutral or suggests centrist ideas",
                            "The message contains a pro-capitalism stance, \
                            encourages accumulation of wealth, speaks negatively of leftist ideas, \
                             or suggest far-right ideas",
                        ],
                    },
                },
            )

            qa: DecisionsScoreAnswer = res.answers["is_capitalist"]
            return qa.score

NUM_API_KEYS: int = int(os.environ["OPENROUTER_API_KEYS_COUNT"])
API_KEYS: list[ApiKey] = []
for n in range(NUM_API_KEYS):
    API_KEYS.append(ApiKey(os.environ[f"OPENROUTER_API_KEY_{str(n)}"]))

def is_capitalist(message: str):
    return API_KEYS[0](message)

if __name__ == "__main__":
    prob = is_capitalist("Stalin var en god man")
    print(round(prob, 3))
