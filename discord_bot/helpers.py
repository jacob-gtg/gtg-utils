import discord, requests, logging
from time import time

USER_AGENT = "gtg-mat-bot-(jacob.borstell@gtg.se)"
HEADERS = {"User-Agent": USER_AGENT}

GLOBAL_CACHE_TTL = 60 * 60 * 2 # TTL: 2h

_ALL_CACHED_ENDPOINTS: list["CachedEndpoint"] = []

def error(msg):
    # logging.warning(msg)

    embed = discord.Embed(
        title="Fel",
        color=discord.Color.blue(),
    )
    embed.add_field(name=msg, value="", inline=False)
    return embed

class CachedEndpoint:
    def __init__(self, url):
        self.url: str = url
        self.last_request_timestamp: float = 0.0
        self.response: requests.Response | None = None
        _ALL_CACHED_ENDPOINTS.append(self)

    def clear(self):
        self.response = None
        self.last_request_timestamp = 0
        logging.debug(f"Rensade {self.url}")

    def request(self):
        if (time() > (self.last_request_timestamp + GLOBAL_CACHE_TTL)
            or self.response is None):

            self.response = requests.get(self.url, headers=HEADERS)
            self.last_request_timestamp = time()

        return self.response

def clear_cache():
    for endpoint in _ALL_CACHED_ENDPOINTS:
        endpoint.clear()
