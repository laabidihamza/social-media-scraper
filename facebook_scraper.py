"""
Facebook Scraper using Selenium and MongoDB
Collects posts (images, text, and comments) related to a specific topic

Requirements:
pip install selenium pymongo pillow requests webdriver-manager
"""

import time
import os
import hashlib
import logging
from datetime import datetime
from typing import List, Dict, Optional, Any

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, StaleElementReferenceException, WebDriverException
from webdriver_manager.chrome import ChromeDriverManager

from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, PyMongoError
import requests
from PIL import Image
from io import BytesIO

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class FacebookScraper:
    """
    Facebook scraper to collect posts, images, and comments on a specific topic
    """
    
    def __init__(self, mongodb_uri: str = "mongodb://localhost:27017/",
                 db_name: str = "facebook_scraper",
                 headless: bool = False):
        """
        Initialize the Facebook scraper
        
        Args:
            mongodb_uri: MongoDB connection string
            db_name: Database name
            headless: Run browser in headless mode
        """
        self.mongodb_uri = mongodb_uri
        self.db_name = db_name
        self.headless = headless
        
        # Initialize MongoDB connection
        self.db = self._connect_mongodb()
        
        # Collections
        self.posts_collection = self.db['posts']
        self.images_collection = self.db['images']
        
        # Initialize Selenium driver
        self.driver = None
        
        # Create images directory
        self.images_dir = "scraped_images"
        os.makedirs(self.images_dir, exist_ok=True)
    
    def _connect_mongodb(self):
        """Connect to MongoDB"""
        try:
            client = MongoClient(self.mongodb_uri)
            # Test connection
            client.admin.command('ping')
            logger.info("Successfully connected to MongoDB: %s", self.db_name)
            return client[self.db_name]
        except ConnectionFailure as e:
            logger.error("Failed to connect to MongoDB: %s", str(e))
            raise
    
    def _init_driver(self):
        """Initialize Selenium WebDriver"""
        try:
            chrome_options = Options()
            
            if self.headless:
                chrome_options.add_argument('--headless')
            
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--disable-blink-features=AutomationControlled')
            chrome_options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
            
            # Disable images for faster loading (optional)
            # chrome_options.add_experimental_option("prefs", {"profile.managed_default_content_settings.images": 2})
            
            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service, options=chrome_options)
            self.driver.maximize_window()
            
            logger.info("WebDriver initialized successfully")
        except WebDriverException as e:
            logger.error("Failed to initialize WebDriver: %s", str(e))
            raise

    def init_driver(self):
        """Public wrapper to initialize the WebDriver (avoids protected-member access)."""
        return self._init_driver()
    
    def login(self, email: str, password: str):
        """
        Login to Facebook
        
        Args:
            email: Facebook email
            password: Facebook password
        """
        try:
            logger.info("Attempting to login to Facebook...")
            self.driver.get("https://www.facebook.com/")
            time.sleep(3)
            
            # Accept cookies if present
            try:
                cookies_button = self.driver.find_element(
                    By.XPATH, 
                    "//button[@data-cookiebanner='accept_button']"
                )
                cookies_button.click()
                time.sleep(2)
            except NoSuchElementException:
                pass
            
            # Find and fill email
            email_field = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.ID, "email"))
            )
            email_field.send_keys(email)
            
            # Find and fill password
            password_field = self.driver.find_element(By.ID, "pass")
            password_field.send_keys(password)
            
            # Click login button
            login_button = self.driver.find_element(By.NAME, "login")
            login_button.click()
            
            # Wait for login to complete
            time.sleep(5)
            
            logger.info("Successfully logged in to Facebook")
        except WebDriverException as e:
            logger.error("Login failed: %s", str(e))
            raise
    
    def search_topic(self, topic: str):
        """
        Search for a specific topic on Facebook
        
        Args:
            topic: Search query
        """
        try:
            logger.info("Searching for topic: %s", topic)
            
            # Navigate to Facebook search
            search_url = f"https://www.facebook.com/search/posts/?q={topic.replace(' ', '%20')}"
            self.driver.get(search_url)
            time.sleep(5)
            
            # Scroll to load more posts
            self._scroll_page(scrolls=5)
            
            logger.info("Search completed")
        except WebDriverException as e:
            logger.error("Search failed: %s", str(e))
            raise
    
    def _scroll_page(self, scrolls: int = 3, scroll_pause: float = 2.0):
        """
        Scroll page to load more content
        
        Args:
            scrolls: Number of scrolls
            scroll_pause: Pause between scrolls
        """
        for i in range(scrolls):
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(scroll_pause)
            logger.info("Scroll %d/%d completed", i+1, scrolls)
    
    def _download_image(self, image_url: str, post_id: str) -> Optional[str]:
        """
        Download image from URL
        
        Args:
            image_url: URL of the image
            post_id: ID of the post (for filename)
        
        Returns:
            Path to saved image or None
        """
        try:
            response = requests.get(image_url, timeout=10)
            response.raise_for_status()

            # Generate filename
            image_hash = hashlib.md5(image_url.encode()).hexdigest()
            filename = f"{post_id}_{image_hash}.jpg"
            filepath = os.path.join(self.images_dir, filename)

            # Save image
            image = Image.open(BytesIO(response.content))
            image = image.convert('RGB')
            image.save(filepath, 'JPEG', quality=85)

            logger.info("Image saved: %s", filepath)
            return filepath
        except (requests.RequestException, OSError) as e:
            logger.error("Failed to download image %s: %s", image_url, str(e))
            return None
    
    def _extract_post_data(self, post_element) -> Optional[Dict]:
        """
        Extract data from a post element
        
        Args:
            post_element: Selenium WebElement representing a post
        
        Returns:
            Dictionary containing post data
        """
        try:
            post_data = {
                'scraped_at': datetime.utcnow(),
                'text': '',
                'images': [],
                'comments': [],
                'likes': 0,
                'shares': 0,
                'post_url': '',
                'author': ''
            }
            
            # Extract post text
            try:
                text_elements = post_element.find_elements(
                    By.CSS_SELECTOR,
                    "div[data-ad-preview='message'], div[dir='auto']"
                )
                for elem in text_elements:
                    text = elem.text.strip()
                    if len(text) > len(post_data['text']):
                        post_data['text'] = text
            except (StaleElementReferenceException, NoSuchElementException) as e:
                logger.warning("Could not extract text: %s", str(e))
            
            # Extract images
            try:
                image_elements = post_element.find_elements(By.TAG_NAME, "img")
                for img in image_elements:
                    src = img.get_attribute('src')
                    if src and 'scontent' in src:  # Facebook CDN images
                        post_data['images'].append(src)
            except (StaleElementReferenceException, NoSuchElementException) as e:
                logger.warning("Could not extract images: %s", str(e))
            
            # Extract post URL (if available)
            try:
                link_elements = post_element.find_elements(By.TAG_NAME, "a")
                for link in link_elements:
                    href = link.get_attribute('href')
                    if href and ('/posts/' in href or '/photos/' in href):
                        post_data['post_url'] = href
                        break
            except (StaleElementReferenceException, NoSuchElementException) as e:
                logger.warning("Could not extract post URL: %s", str(e))
            
            return post_data if post_data['text'] or post_data['images'] else None
            
        except (StaleElementReferenceException, NoSuchElementException) as e:
            logger.error("Failed to extract post data: %s", str(e))
            return None
    
    def _extract_comments(self, post_element) -> List[Dict]:
        """
        Extract comments from a post
        
        Args:
            post_element: Selenium WebElement representing a post
        
        Returns:
            List of comment dictionaries
        """
        comments = []
        
        try:
            # Try to click "View more comments" button
            try:
                view_more = post_element.find_element(
                    By.XPATH,
                    ".//span[contains(text(), 'View more comments')]"
                )
                view_more.click()
                time.sleep(2)
            except NoSuchElementException:
                pass
            
            # Extract comment elements
            comment_elements = post_element.find_elements(
                By.CSS_SELECTOR, 
                "div[role='article']"
            )
            
            for comment_elem in comment_elements[:10]:  # Limit to 10 comments
                try:
                    comment_text = comment_elem.text.strip()
                    if comment_text:
                        comments.append({
                            'text': comment_text,
                            'scraped_at': datetime.utcnow()
                        })
                except (StaleElementReferenceException, NoSuchElementException, AttributeError):
                    continue
                    
        except (StaleElementReferenceException, NoSuchElementException) as e:
            logger.warning("Failed to extract comments: %s", str(e))
        
        return comments
    
    def scrape_posts(self, topic: str, max_posts: int = 20) -> List[Dict]:
        """
        Scrape posts related to a topic
        
        Args:
            topic: Search topic
            max_posts: Maximum number of posts to scrape
        
        Returns:
            List of scraped posts
        """
        scraped_posts = []
        
        try:
            # Search for topic
            self.search_topic(topic)
            
            # Find all post elements
            post_elements = self.driver.find_elements(
                By.CSS_SELECTOR, 
                "div[role='article']"
            )
            
            logger.info("Found %d posts", len(post_elements))
            
            for idx, post_elem in enumerate(post_elements[:max_posts]):
                try:
                    logger.info("Scraping post %d/%d", idx + 1, min(len(post_elements), max_posts))
                    
                    # Extract post data
                    post_data = self._extract_post_data(post_elem)

                    if not post_data:
                        continue

                    # ensure post_data is a dict for downstream code; make an explicit dict copy
                    assert isinstance(post_data, dict)
                    new_post: Dict[str, Any] = dict(post_data)
                    
                    # Add topic to post data
                    new_post['topic'] = topic
                    
                    # Generate post ID
                    post_id = hashlib.md5(
                        f"{new_post['text']}{new_post['post_url']}".encode()
                    ).hexdigest()
                    new_post['_id'] = post_id
                    
                    # Download images
                    downloaded_images = []
                    for img_url in new_post['images'][:5]:  # Limit to 5 images
                        img_path = self._download_image(img_url, post_id)
                        if img_path:
                            downloaded_images.append({
                                'url': img_url,
                                'local_path': img_path
                            })
                    
                    new_post['downloaded_images'] = downloaded_images
                    
                    # Extract comments
                    new_post['comments'] = self._extract_comments(post_elem)

                    # Save to MongoDB
                    self._save_post(new_post)

                    scraped_posts.append(new_post)
                    
                    # Small delay between posts
                    time.sleep(1)
                    
                except (StaleElementReferenceException, WebDriverException) as e:
                    logger.error("Failed to scrape post %d: %s", idx + 1, str(e))
                    continue
            
            logger.info("Successfully scraped %d posts", len(scraped_posts))
            
        except WebDriverException as e:
            logger.error("Scraping failed: %s", str(e))
        
        return scraped_posts
    
    def _save_post(self, post_data: Dict):
        """
        Save post to MongoDB
        
        Args:
            post_data: Post dictionary
        """
        try:
            self.posts_collection.update_one(
                {'_id': post_data['_id']},
                {'$set': post_data},
                upsert=True
            )
            logger.info("Post saved to MongoDB: %s", post_data['_id'])
        except PyMongoError as e:
            logger.error("Failed to save post to MongoDB: %s", str(e))
    
    def close(self):
        """Close browser and connections"""
        if self.driver:
            self.driver.quit()
            logger.info("WebDriver closed")


def main():
    """
    Main execution function
    """
    # Configuration
    FACEBOOK_EMAIL = ""  # Replace with your email
    FACEBOOK_PASSWORD = ""  # Replace with your password
    SEARCH_TOPIC = "Jacques Chirac décès"
    MAX_POSTS = 1
    
    # Initialize scraper
    scraper = FacebookScraper(
        mongodb_uri="mongodb://localhost:27017/",
        db_name="facebook_scraper",
        headless=False  # Set to True to run without GUI
    )
    
    try:
        # Initialize driver
        scraper.init_driver()
        
        # Login to Facebook
        scraper.login(FACEBOOK_EMAIL, FACEBOOK_PASSWORD)
        
        # Scrape posts
        posts = scraper.scrape_posts(SEARCH_TOPIC, max_posts=MAX_POSTS)
        
        # Print summary
        print("\n" + "="*50)
        print("Scraping Summary")
        print("" + "="*50)
        print("Topic:", SEARCH_TOPIC)
        print("Total posts scraped:", len(posts))
        print("Database:", scraper.db_name)
        print("Collection: posts")
        print("" + "="*50 + "\n")

    except (WebDriverException, PyMongoError, requests.RequestException) as e:
        logger.error("Scraping failed: %s", str(e))
    finally:
        scraper.close()


if __name__ == "__main__":
    main()