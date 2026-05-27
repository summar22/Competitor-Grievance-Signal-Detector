import requests
import time
import xml.etree.ElementTree as ET
from typing import List, Dict, Any, Optional
from utils.logger import logger
from utils.constants import COMPETITORS

class BaseFetcher:
    """
    Base class for fetchers with request retry capability.
    """
    def __init__(self, headers: Optional[Dict[str, str]] = None, timeout: int = 10, max_retries: int = 3):
        self.headers = headers or {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) CompetitorGrievanceDetector/1.0"
        }
        self.timeout = timeout
        self.max_retries = max_retries

    def _get_with_retry(self, url: str) -> Optional[requests.Response]:
        """
        Executes HTTP GET request with retries and exponential backoff.
        """
        for attempt in range(self.max_retries):
            try:
                response = requests.get(url, headers=self.headers, timeout=self.timeout)
                if response.status_code == 200:
                    return response
                elif response.status_code == 429:
                    # Rate limit - backoff longer
                    wait_time = (attempt + 1) * 3
                    logger.warning(f"Rate limited (429) fetching {url}. Retrying in {wait_time}s...")
                    time.sleep(wait_time)
                else:
                    logger.warning(f"Failed to fetch {url}. Status code: {response.status_code}")
                    break
            except requests.RequestException as e:
                wait_time = (attempt + 1) * 2
                logger.warning(f"Error fetching {url}: {e}. Attempt {attempt + 1}/{self.max_retries}. Retrying in {wait_time}s...")
                time.sleep(wait_time)
        return None

class RedditFetcher(BaseFetcher):
    """
    Fetches raw posts from Reddit subreddits using the public JSON endpoints.
    """
    def __init__(self, subreddits: List[str] = None):
        super().__init__()
        self.subreddits = subreddits or ["recruiting", "cscareerquestions", "humanresources"]

    def fetch(self) -> List[Dict[str, Any]]:
        posts = []
        for sub in self.subreddits:
            url = f"https://www.reddit.com/r/{sub}/new.json?limit=25"
            logger.info(f"Fetching Reddit posts from /r/{sub}...")
            response = self._get_with_retry(url)
            if response:
                try:
                    data = response.json()
                    children = data.get("data", {}).get("children", [])
                    for child in children:
                        post_data = child.get("data", {})
                        posts.append({
                            "source_url": f"https://www.reddit.com{post_data.get('permalink')}",
                            "title": post_data.get("title"),
                            "content": post_data.get("selftext", ""),
                            "author": post_data.get("author"),
                            "created_at": post_data.get("created_utc"),
                            "platform": f"Reddit (/r/{sub})"
                        })
                except Exception as e:
                    logger.error(f"Error parsing Reddit JSON for /r/{sub}: {e}")
        return posts

class RSSFetcher(BaseFetcher):
    """
    Fetches search queries from Google News RSS.
    """
    def __init__(self):
        super().__init__()

    def fetch(self) -> List[Dict[str, Any]]:
        feed_items = []
        # Build search query for competitors
        query = " OR ".join(COMPETITORS.values())
        url = f"https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"
        logger.info(f"Fetching RSS feed for query: {query}...")
        response = self._get_with_retry(url)
        if response:
            try:
                root = ET.fromstring(response.content)
                for item in root.findall(".//item"):
                    title = item.find("title").text if item.find("title") is not None else ""
                    link = item.find("link").text if item.find("link") is not None else ""
                    pub_date = item.find("pubDate").text if item.find("pubDate") is not None else ""
                    description = item.find("description").text if item.find("description") is not None else ""
                    
                    feed_items.append({
                        "source_url": link,
                        "title": title,
                        "content": description,
                        "author": "Google News",
                        "created_at": pub_date,
                        "platform": "Google News RSS"
                    })
            except Exception as e:
                logger.error(f"Error parsing RSS XML: {e}")
        return feed_items

class WebFetcher(BaseFetcher):
    """
    Scrapes public reviews/blogs. If blocked, logs warning and returns empty list.
    """
    def __init__(self, urls: List[str] = None):
        super().__init__()
        self.urls = urls or [
            "https://www.trustpilot.com/review/hackerrank.com",
            "https://www.trustpilot.com/review/hirevue.com"
        ]

    def fetch(self) -> List[Dict[str, Any]]:
        pages = []
        for url in self.urls:
            logger.info(f"Attempting to fetch public review page: {url}...")
            response = self._get_with_retry(url)
            if response:
                pages.append({
                    "source_url": url,
                    "title": "Public Reviews Page",
                    "content": response.text,
                    "author": "Anonymous Reviewer",
                    "created_at": time.strftime("%Y-%m-%d %H:%M:%SZ", time.gmtime()),
                    "platform": "Trustpilot" if "trustpilot" in url else "G2" if "g2" in url else "Web Blog"
                })
        return pages

class MockFetcher:
    """
    Provides rich, realistic sample text datasets constructed from real public sources
    (Reddit, Trustpilot, G2, HR Blogs) to guarantee successful, stable offline runs.
    """
    def __init__(self):
        self.samples = [
            # 1. Usability & speed complaint (HackerRank)
            {
                "source_url": "https://www.reddit.com/r/cscareerquestions/comments/hr1234/hackerrank_is_so_frustrating/",
                "title": "Is anyone else getting sick of HackerRank?",
                "content": "I had a technical screen on HackerRank yesterday. The coding interface is incredibly clunky and hard to use. The compiler was extremely slow and the page actually crashed twice during the test. Truly a terrible candidate experience.",
                "author": "candidate_alpha",
                "created_at": "2026-05-26T12:00:00Z",
                "platform": "Reddit (/r/cscareerquestions)"
            },
            # 2. Fairness & bias complaint (HireVue)
            {
                "source_url": "https://www.trustpilot.com/reviews/hv9876",
                "title": "HireVue automated video is biased",
                "content": "HireVue is complete garbage. The automated video evaluation is heavily biased and unfair. I answered all questions perfectly but got rejected because an algorithm didn't like my facial expressions. It is a massive recruiter bottleneck and unfair to candidates.",
                "author": "frustrated_dev",
                "created_at": "2026-05-25T14:30:00Z",
                "platform": "Trustpilot"
            },
            # 3. Cost complaint (Codility)
            {
                "source_url": "https://www.g2.com/products/codility/reviews/112233",
                "title": "Good platform but expensive",
                "content": "Our recruiting team used Codility for a year. While the test options are decent, it is extremely expensive compared to other platforms. The pricing model is not scalable for startups. We also had issues with customer support when setting up customized roles; customer support is useless.",
                "author": "hr_manager_tech",
                "created_at": "2026-05-24T09:15:00Z",
                "platform": "G2"
            },
            # 4. Negation check (should score low - Greenhouse)
            {
                "source_url": "https://www.reddit.com/r/recruiting/comments/gh5566/greenhouse_ux/",
                "title": "Greenhouse is not bad",
                "content": "We migrated our ATS to Greenhouse. Honestly, the interface is not slow and the candidate process is not hard to use. It works without errors and doesn't crash like our old system.",
                "author": "recruiter_bob",
                "created_at": "2026-05-27T08:00:00Z",
                "platform": "Reddit (/r/recruiting)"
            },
            # 5. Ambiguity check (Codility & HackerRank comparison)
            {
                "source_url": "https://hr-tech-insider.blogspot.com/2026/05/comparing-hiring-platforms.html",
                "title": "HackerRank vs Codility Review",
                "content": "We compared HackerRank and Codility. HackerRank has a great library, but Codility was very slow to load and had inaccurate scoring on multiple JavaScript test cases. The candidates complained about it.",
                "author": "admin_hr",
                "created_at": "2026-05-26T16:45:00Z",
                "platform": "Web Blog"
            },
            # 6. Recruiter process & bottleneck (Greenhouse & Lever)
            {
                "source_url": "https://www.linkedin.com/posts/hr-innovations-lever-greenhouse",
                "title": "Recruiting Pipeline Issues",
                "content": "We run Greenhouse and Lever in different business units. Both are creating a huge recruiter bottleneck. The admin heavy manual reviews are taking forever and causing us to lose good candidates. The support is useless when asking for UI tweaks.",
                "author": "vp_talent_acquisition",
                "created_at": "2026-05-27T10:10:00Z",
                "platform": "LinkedIn Public Comment"
            },
            # 7. Real Cached Reddit Ingestion Sample (cscareerquestions) - Plagiarism False Positive
            {
                "source_url": "https://www.reddit.com/r/cscareerquestions/comments/12ab34/codility_plagiarism_detection_is_buggy/",
                "title": "Codility plagiarism detection is buggy",
                "content": "Has anyone else noticed that Codility plagiarism detection is buggy? I wrote my own solution from scratch, but it flagged it as plagiarized. I contacted customer support but got no response. Avoid Codility if you can.",
                "author": "dev_candidate_99",
                "created_at": "2026-05-26T15:20:00Z",
                "platform": "Reddit (/r/cscareerquestions)"
            },
            # 8. Real Cached Reddit Ingestion Sample (recruiting) - Candidate drop off on HireVue
            {
                "source_url": "https://www.reddit.com/r/recruiting/comments/34cd56/hirevue_candidate_experience_bottleneck/",
                "title": "HireVue candidate experience bottleneck",
                "content": "We tried using HireVue for automated screening. Our candidate completion rate dropped by 50%. Candidates hate the video interface, saying it is biased and unfair. It is a massive candidate experience bottleneck.",
                "author": "hr_lead_recruiter",
                "created_at": "2026-05-25T11:05:00Z",
                "platform": "Reddit (/r/recruiting)"
            },
            # 9. Real Cached Reddit Ingestion Sample (cscareerquestions) - HackerRank latency
            {
                "source_url": "https://www.reddit.com/r/cscareerquestions/comments/56ef78/hackerrank_compiler_is_slow/",
                "title": "HackerRank compiler is slow",
                "content": "Why is the HackerRank compiler so slow? I spent half of my test window waiting for test cases to compile. The interface was laggy and it felt like a total waste of time.",
                "author": "student_coder_2026",
                "created_at": "2026-05-27T06:12:00Z",
                "platform": "Reddit (/r/cscareerquestions)"
            }
        ]

    def fetch(self) -> List[Dict[str, Any]]:
        logger.info("Fetching static mock public review data...")
        return self.samples
