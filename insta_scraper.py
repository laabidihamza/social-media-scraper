"""
Instagram Scraper using Selenium and MongoDB
Collects posts (images, text, and comments) related to a specific hashtag

Requirements:
pip install selenium pymongo pillow requests webdriver-manager
"""

import time
import os
import hashlib
import logging
from datetime import datetime
from typing import List, Dict, Optional

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager

from pymongo import MongoClient
from pymongo.errors import ConnectionFailure
import requests
from PIL import Image
from io import BytesIO

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class InstagramScraper:
    """
    Instagram scraper to collect posts, images, and comments on a specific hashtag
    """
    
    def __init__(self, mongodb_uri: str = "mongodb://localhost:27017/",
                 db_name: str = "instagram_scraper",
                 headless: bool = False):
        """
        Initialize the Instagram scraper
        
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
        self.images_dir = "instagram_images"
        os.makedirs(self.images_dir, exist_ok=True)
    
    def _connect_mongodb(self):
        """Connect to MongoDB"""
        try:
            client = MongoClient(self.mongodb_uri)
            client.admin.command('ping')
            logger.info(f"Successfully connected to MongoDB: {self.db_name}")
            return client[self.db_name]
        except ConnectionFailure as e:
            logger.error(f"Failed to connect to MongoDB: {str(e)}")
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
            
            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service, options=chrome_options)
            self.driver.maximize_window()
            
            logger.info("WebDriver initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize WebDriver: {str(e)}")
            raise
    
    def login(self, username: str, password: str):
        """
        Login to Instagram
        
        Args:
            username: Instagram username
            password: Instagram password
        """
        try:
            logger.info("Attempting to login to Instagram...")
            self.driver.get("https://www.instagram.com/")
            time.sleep(3)
            
            # Accept cookies if present
            try:
                cookies_button = WebDriverWait(self.driver, 5).until(
                    EC.element_to_be_clickable((By.XPATH, "//button[contains(text(), 'Accept')]"))
                )
                cookies_button.click()
                time.sleep(2)
            except:
                pass
            
            # Find and fill username
            username_field = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.NAME, "username"))
            )
            username_field.send_keys(username)
            
            # Find and fill password
            password_field = self.driver.find_element(By.NAME, "password")
            password_field.send_keys(password)
            
            # Click login button
            login_button = self.driver.find_element(By.XPATH, "//button[@type='submit']")
            login_button.click()
            
            # Wait for login to complete
            time.sleep(5)
            
            # Handle "Save Info" prompt
            try:
                not_now = WebDriverWait(self.driver, 5).until(
                    EC.element_to_be_clickable((By.XPATH, "//button[contains(text(), 'Not Now')]"))
                )
                not_now.click()
                time.sleep(2)
            except:
                pass
            
            # Handle notifications prompt
            try:
                not_now = WebDriverWait(self.driver, 5).until(
                    EC.element_to_be_clickable((By.XPATH, "//button[contains(text(), 'Not Now')]"))
                )
                not_now.click()
                time.sleep(2)
            except:
                pass
            
            logger.info("Successfully logged in to Instagram")
        except Exception as e:
            logger.error(f"Login failed: {str(e)}")
            raise
    
    def search_hashtag(self, hashtag: str):
        """
        Search for a specific hashtag on Instagram
        
        Args:
            hashtag: Hashtag to search (without #)
        """
        try:
            logger.info(f"Searching for hashtag: #{hashtag}")
            
            # Remove # if present
            hashtag = hashtag.replace('#', '')
            
            # Navigate to hashtag page
            hashtag_url = f"https://www.instagram.com/explore/tags/{hashtag}/"
            self.driver.get(hashtag_url)
            time.sleep(5)
            
            logger.info("Hashtag page loaded")
        except Exception as e:
            logger.error(f"Search failed: {str(e)}")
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
            logger.info(f"Scroll {i+1}/{scrolls} completed")
    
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
            
            logger.info(f"Image saved: {filepath}")
            return filepath
        except Exception as e:
            logger.error(f"Failed to download image {image_url}: {str(e)}")
            return None
    
    def _open_post(self, post_link):
        """
        Open a post in the same window
        
        Args:
            post_link: WebElement of the post link
        """
        try:
            post_link.click()
            time.sleep(3)
            return True
        except Exception as e:
            logger.warning(f"Failed to open post: {str(e)}")
            return False
    
    def _extract_post_details(self) -> Optional[Dict]:
        """
        Extract details from an opened post
        
        Returns:
            Dictionary containing post data
        """
        try:
            post_data = {
                'scraped_at': datetime.utcnow(),
                'caption': '',
                'images': [],
                'comments': [],
                'likes': '',
                'author': '',
                'post_url': self.driver.current_url
            }
            
            # Extract author
            try:
                author_elem = self.driver.find_element(By.XPATH, "//a[@role='link']/span")
                post_data['author'] = author_elem.text
            except:
                pass
            
            # Extract caption
            try:
                caption_elements = self.driver.find_elements(
                    By.XPATH, 
                    "//h1[contains(@class, 'x1lliihq')]"
                )
                for elem in caption_elements:
                    text = elem.text.strip()
                    if text:
                        post_data['caption'] = text
                        break
            except:
                pass
            
            # Extract image URL
            try:
                img_elem = self.driver.find_element(By.XPATH, "//img[@class and contains(@src, 'instagram')]")
                img_url = img_elem.get_attribute('src')
                if img_url:
                    post_data['images'].append(img_url)
            except:
                pass
            
            # Extract likes
            try:
                likes_elem = self.driver.find_element(
                    By.XPATH, 
                    "//span[contains(text(), 'like')] | //span[contains(text(), 'Like')]"
                )
                post_data['likes'] = likes_elem.text
            except:
                pass
            
            # Extract comments
            try:
                # Scroll comments section
                comments_section = self.driver.find_element(By.XPATH, "//ul[@role='list']")
                
                comment_elements = self.driver.find_elements(
                    By.XPATH,
                    "//div[@role='button']//span[contains(@class, 'x193iq5w')]"
                )
                
                for comment_elem in comment_elements[:15]:  # Limit to 15 comments
                    try:
                        comment_text = comment_elem.text.strip()
                        if comment_text and len(comment_text) > 3:
                            post_data['comments'].append({
                                'text': comment_text,
                                'scraped_at': datetime.utcnow()
                            })
                    except:
                        continue
            except Exception as e:
                logger.warning(f"Failed to extract comments: {str(e)}")
            
            return post_data if post_data['caption'] or post_data['images'] else None
            
        except Exception as e:
            logger.error(f"Failed to extract post details: {str(e)}")
            return None
    
    def scrape_posts(self, hashtag: str, max_posts: int = 20) -> List[Dict]:
        """
        Scrape posts from a hashtag
        
        Args:
            hashtag: Hashtag to scrape
            max_posts: Maximum number of posts to scrape
        
        Returns:
            List of scraped posts
        """
        scraped_posts = []
        
        try:
            # Search hashtag
            self.search_hashtag(hashtag)
            
            # Scroll to load more posts
            self._scroll_page(scrolls=3)
            
            # Find all post links
            post_links = self.driver.find_elements(
                By.XPATH,
                "//a[contains(@href, '/p/')]"
            )
            
            logger.info(f"Found {len(post_links)} posts")
            
            # Scrape each post
            for idx, post_link in enumerate(post_links[:max_posts]):
                try:
                    logger.info(f"Scraping post {idx + 1}/{min(len(post_links), max_posts)}")
                    
                    # Get post URL before clicking
                    post_url = post_link.get_attribute('href')
                    
                    # Open post
                    if not self._open_post(post_link):
                        continue
                    
                    # Extract post details
                    post_data = self._extract_post_details()
                    
                    if not post_data:
                        # Close post and continue
                        self.driver.back()
                        time.sleep(2)
                        continue
                    
                    # Add hashtag to post data
                    post_data['hashtag'] = hashtag
                    post_data['post_url'] = post_url
                    
                    # Generate post ID
                    post_id = hashlib.md5(post_url.encode()).hexdigest()
                    post_data['_id'] = post_id
                    
                    # Download images
                    downloaded_images = []
                    for img_url in post_data['images'][:5]:
                        img_path = self._download_image(img_url, post_id)
                        if img_path:
                            downloaded_images.append({
                                'url': img_url,
                                'local_path': img_path
                            })
                    
                    post_data['downloaded_images'] = downloaded_images
                    
                    # Save to MongoDB
                    self._save_post(post_data)
                    
                    scraped_posts.append(post_data)
                    
                    # Go back to hashtag page
                    self.driver.back()
                    time.sleep(2)
                    
                except Exception as e:
                    logger.error(f"Failed to scrape post {idx + 1}: {str(e)}")
                    # Try to go back
                    try:
                        self.driver.back()
                        time.sleep(2)
                    except:
                        pass
                    continue
            
            logger.info(f"Successfully scraped {len(scraped_posts)} posts")
            
        except Exception as e:
            logger.error(f"Scraping failed: {str(e)}")
        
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
            logger.info(f"Post saved to MongoDB: {post_data['_id']}")
        except Exception as e:
            logger.error(f"Failed to save post to MongoDB: {str(e)}")
    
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
    INSTAGRAM_USERNAME = ""  # Replace with your username
    INSTAGRAM_PASSWORD = ""  # Replace with your password
    HASHTAG = "jacqueschirac"  # Without #
    MAX_POSTS = 20
    
    # Initialize scraper
    scraper = InstagramScraper(
        mongodb_uri="mongodb://localhost:27017/",
        db_name="instagram_scraper",
        headless=False
    )
    
    try:
        # Initialize driver
        scraper._init_driver()
        
        # Login to Instagram
        scraper.login(INSTAGRAM_USERNAME, INSTAGRAM_PASSWORD)
        
        # Scrape posts
        posts = scraper.scrape_posts(HASHTAG, max_posts=MAX_POSTS)
        
        # Print summary
        print(f"\n{'='*50}")
        print(f"Scraping Summary")
        print(f"{'='*50}")
        print(f"Hashtag: #{HASHTAG}")
        print(f"Total posts scraped: {len(posts)}")
        print(f"Database: {scraper.db_name}")
        print(f"Collection: posts")
        print(f"{'='*50}\n")
        
    except Exception as e:
        logger.error(f"Scraping failed: {str(e)}")
    finally:
        scraper.close()


if __name__ == "__main__":
    main()