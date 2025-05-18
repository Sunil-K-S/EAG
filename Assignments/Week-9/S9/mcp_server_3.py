from mcp.server.fastmcp import FastMCP, Context
import httpx
from bs4 import BeautifulSoup
from typing import List, Dict, Optional, Any
from dataclasses import dataclass
import urllib.parse
import sys
import traceback
import asyncio
from datetime import datetime, timedelta
import time
import re
from pydantic import BaseModel, Field
from models import SearchInput, UrlInput
from models import PythonCodeOutput  # Import the models we need
import random
from concurrent.futures import ThreadPoolExecutor
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


@dataclass
class SearchResult:
    title: str
    link: str
    snippet: str
    position: int


class RateLimiter:
    def __init__(self, requests_per_minute: int = 30):
        self.requests_per_minute = requests_per_minute
        self.requests = []

    async def acquire(self):
        now = datetime.now()
        # Remove requests older than 1 minute
        self.requests = [
            req for req in self.requests if now - req < timedelta(minutes=1)
        ]

        if len(self.requests) >= self.requests_per_minute:
            # Wait until we can make another request
            wait_time = 60 - (now - self.requests[0]).total_seconds()
            if wait_time > 0:
                await asyncio.sleep(wait_time)

        self.requests.append(now)


class DuckDuckGoSearcher:
    BASE_URL = "https://html.duckduckgo.com/html"
    USER_AGENTS = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.1 Safari/605.1.15",
        # Add more user agents if desired
    ]
    HEADERS_BASE = {
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Referer": "https://duckduckgo.com/",
        "DNT": "1",
        "Upgrade-Insecure-Requests": "1",
    }

    def __init__(self):
        self.rate_limiter = RateLimiter()

    def format_results_for_llm(self, results: List[SearchResult]) -> str:
        """Format results in a natural language style that's easier for LLMs to process"""
        if not results:
            return "No results were found for your search query. This could be due to DuckDuckGo's bot detection or the query returned no matches. Please try rephrasing your search or try again in a few minutes."

        output = []
        output.append(f"Found {len(results)} search results:\n")

        for result in results:
            output.append(f"{result.position}. {result.title}")
            output.append(f"   URL: {result.link}")
            output.append(f"   Summary: {result.snippet}")
            output.append("")  # Empty line between results

        return "\n".join(output)

    async def search(
        self, query: str, ctx: Context, max_results: int = 10
    ) -> List[SearchResult]:
        try:
            # Apply rate limiting
            await self.rate_limiter.acquire()

            # Create form data for POST request
            data = {
                "q": query,
                "b": "",
                "kl": "",
            }

            await ctx.info(f"Searching DuckDuckGo for: {query}")

            headers = dict(self.HEADERS_BASE)
            headers["User-Agent"] = random.choice(self.USER_AGENTS)

            async with httpx.AsyncClient(follow_redirects=True) as client:
                # Step 1: GET homepage to get cookies
                resp = await client.get("https://duckduckgo.com/", headers=headers, timeout=10.0)
                # Add a random delay to mimic human behavior
                await asyncio.sleep(random.uniform(1, 2))
                # Step 2: POST search with cookies and headers
                result = await client.post(
                    self.BASE_URL, data=data, headers=headers, timeout=30.0
                )
                if result.status_code in (429, 403, 202):
                    await ctx.error("DuckDuckGo is rate-limiting or blocking this request. Try again later.")
                    return []
                if "detected unusual traffic" in result.text.lower() or "captcha" in result.text.lower():
                    await ctx.error("DuckDuckGo detected bot traffic or CAPTCHA. Try again later.")
                    return []

            # Parse HTML result
            soup = BeautifulSoup(result.text, "html.parser")
            if not soup:
                await ctx.error("Failed to parse HTML result")
                return []

            results = []
            for result in soup.select(".result"):
                title_elem = result.select_one(".result__title")
                if not title_elem:
                    continue

                link_elem = title_elem.find("a")
                if not link_elem:
                    continue

                title = link_elem.get_text(strip=True)
                link = link_elem.get("href", "")

                # Skip ad results
                if "y.js" in link:
                    continue

                # Clean up DuckDuckGo redirect URLs
                if link.startswith("//duckduckgo.com/l/?uddg="):
                    link = urllib.parse.unquote(link.split("uddg=")[1].split("&")[0])

                snippet_elem = result.select_one(".result__snippet")
                snippet = snippet_elem.get_text(strip=True) if snippet_elem else ""

                results.append(
                    SearchResult(
                        title=title,
                        link=link,
                        snippet=snippet,
                        position=len(results) + 1,
                    )
                )

                if len(results) >= max_results:
                    break

            await ctx.info(f"Successfully found {len(results)} results")
            return results

        except httpx.TimeoutException:
            await ctx.error("Search request timed out")
            return []
        except httpx.HTTPError as e:
            await ctx.error(f"HTTP error occurred: {str(e)}")
            return []
        except Exception as e:
            await ctx.error(f"Unexpected error during search: {str(e)}")
            traceback.print_exc(file=sys.stderr)
            return []


class WebContentFetcher:
    def __init__(self):
        self.rate_limiter = RateLimiter(requests_per_minute=20)

    async def fetch_and_parse(self, url: str, ctx: Context) -> str:
        """Fetch and parse content from a webpage"""
        try:
            await self.rate_limiter.acquire()

            await ctx.info(f"Fetching content from: {url}")

            async with httpx.AsyncClient() as client:
                result = await client.get(
                    url,
                    headers={
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 Edg/122.0.2365.80"
                    },
                    follow_redirects=True,
                    timeout=30.0,
                )
                result.raise_for_status()

            # Parse the HTML
            soup = BeautifulSoup(result.text, "html.parser")

            # Remove script and style elements
            for element in soup(["script", "style", "nav", "header", "footer"]):
                element.decompose()

            # Get the text content
            text = soup.get_text()

            # Clean up the text
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            text = " ".join(chunk for chunk in chunks if chunk)

            # Remove extra whitespace
            text = re.sub(r"\s+", " ", text).strip()

            # Truncate if too long
            if len(text) > 8000:
                text = text[:8000] + "... [content truncated]"

            await ctx.info(
                f"Successfully fetched and parsed content ({len(text)} characters)"
            )
            return text

        except httpx.TimeoutException:
            await ctx.error(f"Request timed out for URL: {url}")
            return "Error: The request timed out while trying to fetch the webpage."
        except httpx.HTTPError as e:
            await ctx.error(f"HTTP error occurred while fetching {url}: {str(e)}")
            return f"Error: Could not access the webpage ({str(e)})"
        except Exception as e:
            await ctx.error(f"Error fetching content from {url}: {str(e)}")
            return f"Error: An unexpected error occurred while fetching the webpage ({str(e)})"


# Initialize FastMCP server
mcp = FastMCP("ddg-search")
searcher = DuckDuckGoSearcher()
fetcher = WebContentFetcher()


@mcp.tool()
async def duckduckgo_search_results(input: SearchInput, ctx: Context) -> str:
    """Search DuckDuckGo. Usage: input={"input": {"query": "latest AI developments", "max_results": 5} } result = await mcp.call_tool('duckduckgo_search_results', input)"""
    try:
        results = await searcher.search(input.query, ctx, input.max_results)
        return PythonCodeOutput(result=searcher.format_results_for_llm(results))
    except Exception as e:
        traceback.print_exc(file=sys.stderr)
        return f"An error occurred while searching: {str(e)}"


@mcp.tool()
async def download_raw_html_from_url(input: UrlInput, ctx: Context) -> str:
    """Fetch webpage content. Usage: input={"input": {"url": "https://example.com"} } result = await mcp.call_tool('download_raw_html_from_url', input)"""
    return PythonCodeOutput(result=await fetcher.fetch_and_parse(input.url, ctx))


@mcp.tool()
async def duckduckgo_search_selenium(input: SearchInput, ctx: Context) -> str:
    """⚠️ SLOW/UNRELIABLE: Use only if specifically required. Prefer duckduckgo_search_results for general web search.\nSearch DuckDuckGo using Selenium (headless Chrome). Usage: input={"input": {"query": "Don Tapscott", "max_results": 5} } result = await mcp.call_tool('duckduckgo_search_selenium', input)"""
    query = input.query
    max_results = getattr(input, 'max_results', 5)

    def run_selenium_search(query, max_results):
        options = Options()
        options.add_argument('--headless')
        options.add_argument('--disable-gpu')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        driver = webdriver.Chrome(options=options)
        try:
            driver.get('https://duckduckgo.com/')
            search_box = driver.find_element(By.NAME, 'q')
            search_box.send_keys(query)
            search_box.submit()
            driver.implicitly_wait(3)
            results = []
            for result in driver.find_elements(By.CSS_SELECTOR, '.result')[:max_results]:
                title_elem = result.find_element(By.CSS_SELECTOR, '.result__title')
                link_elem = title_elem.find_element(By.TAG_NAME, 'a')
                title = link_elem.text
                link = link_elem.get_attribute('href')
                snippet_elem = result.find_elements(By.CSS_SELECTOR, '.result__snippet')
                snippet = snippet_elem[0].text if snippet_elem else ''
                results.append(f"{title}\nURL: {link}\nSummary: {snippet}")
            return '\n\n'.join(results) if results else 'No results found.'
        finally:
            driver.quit()

    loop = asyncio.get_event_loop()
    with ThreadPoolExecutor() as pool:
        result = await loop.run_in_executor(pool, run_selenium_search, query, max_results)
    return PythonCodeOutput(result=result)


@mcp.tool()
async def duckduckgo_search_and_fetch(input: SearchInput, ctx: Context) -> str:
    """⚠️ SLOW/UNRELIABLE: Use only if specifically required. Prefer duckduckgo_search_results for general web search.\nSearch DuckDuckGo using Selenium, then fetch and parse the main content of the first result. Usage: input={"input": {"query": "Don Tapscott", "max_results": 5} } result = await mcp.call_tool('duckduckgo_search_and_fetch', input)"""
    query = input.query
    max_results = getattr(input, 'max_results', 5)

    await ctx.info(f"[duckduckgo_search_and_fetch] Starting Selenium search for: {query}")

    def run_selenium_search(query, max_results):
        options = Options()
        options.add_argument('--headless')
        options.add_argument('--disable-gpu')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        driver = webdriver.Chrome(options=options)
        try:
            print(f"[Selenium] Navigating to DuckDuckGo for query: {query}")
            driver.get('https://duckduckgo.com/')
            search_box = driver.find_element(By.NAME, 'q')
            search_box.send_keys(query)
            search_box.submit()
            # Wait for results to load
            try:
                WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, '.result'))
                )
            except Exception as e:
                print(f"[Selenium] Timeout waiting for results: {e}")
            results = []
            result_elems = driver.find_elements(By.CSS_SELECTOR, '.result')
            print(f"[Selenium] Found {len(result_elems)} result elements")
            for result in result_elems[:max_results]:
                try:
                    title_elem = result.find_element(By.CSS_SELECTOR, '.result__title')
                    link_elem = title_elem.find_element(By.TAG_NAME, 'a')
                    title = link_elem.text
                    link = link_elem.get_attribute('href')
                    snippet_elem = result.find_elements(By.CSS_SELECTOR, '.result__snippet')
                    snippet = snippet_elem[0].text if snippet_elem else ''
                    print(f"[Selenium] Result: {title} | {link}")
                    results.append({'title': title, 'link': link, 'snippet': snippet})
                except Exception as e:
                    print(f"[Selenium] Error parsing result: {e}")
            if not results:
                print("[Selenium] No results found. Page source:")
                print(driver.page_source)
            print(f"[Selenium] Selenium search complete. Returning {len(results)} results.")
            return results
        finally:
            driver.quit()

    loop = asyncio.get_event_loop()
    with ThreadPoolExecutor() as pool:
        try:
            results = await asyncio.wait_for(
                loop.run_in_executor(pool, run_selenium_search, query, max_results),
                timeout=30  # seconds
            )
        except asyncio.TimeoutError:
            await ctx.error("[duckduckgo_search_and_fetch] Selenium search timed out after 30 seconds.")
            return PythonCodeOutput(result="Selenium search timed out.")

    await ctx.info(f"[duckduckgo_search_and_fetch] Selenium search complete. {len(results) if results else 0} results found.")

    if not results:
        await ctx.error("[duckduckgo_search_and_fetch] No results found.")
        return PythonCodeOutput(result="No results found.")

    first_url = results[0]['link']
    await ctx.info(f"[duckduckgo_search_and_fetch] Fetching and parsing first result: {first_url}")
    try:
        fetched_content = await fetcher.fetch_and_parse(first_url, ctx)
        await ctx.info(f"[duckduckgo_search_and_fetch] Successfully fetched and parsed first result.")
    except Exception as e:
        await ctx.error(f"[duckduckgo_search_and_fetch] Error fetching/parsing first result: {e}")
        fetched_content = f"Error fetching/parsing first result: {e}"

    # Format output
    output = []
    output.append("DuckDuckGo Search Results:")
    for idx, r in enumerate(results, 1):
        output.append(f"{idx}. {r['title']}\nURL: {r['link']}\nSummary: {r['snippet']}")
    output.append("\n---\nFetched Content from First Result:\n")
    output.append(fetched_content)
    return PythonCodeOutput(result="\n\n".join(output))


if __name__ == "__main__":
    print("mcp_server_3.py starting")
    if len(sys.argv) > 1 and sys.argv[1] == "dev":
            mcp.run()  # Run without transport for dev server
    else:
        mcp.run(transport="stdio")  # Run with stdio for direct execution
        print("\nShutting down...")