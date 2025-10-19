## Question 3: Facebook/Instagram Scraper

### Overview
Python scraper using Selenium to collect posts (images, text, comments) from Facebook or Instagram on a specific topic, storing data in MongoDB.

### Features
- ✅ Selenium-based web scraping
- ✅ MongoDB integration
- ✅ Image downloading and storage
- ✅ Comment extraction
- ✅ Clean, well-documented code
- ✅ Error handling and logging
- ✅ Duplicate detection
- ✅ Data export functionality

---

## Quick Start Guide

### Windows Prerequisites

#### 1. Install Python 3.8+
```cmd
# Download from python.org
# Check installation:
python --version
```

#### 2. Install MongoDB
```cmd
# Download MongoDB Community Server
# Install with default settings
# Start service:
net start MongoDB
```

#### 3. Install Chrome Browser
```cmd
# Download from google.com/chrome
```

### Project Setup

#### Step 1: Create Project Directory
```cmd
mkdir scraper_project
cd scraper_project
```

#### Step 2: Create Virtual Environment
```cmd
python -m venv venv
venv\Scripts\activate
```

#### Step 3: Install Dependencies
```cmd
pip install selenium pymongo pillow requests beautifulsoup4 webdriver-manager
```

#### Step 4: Save Scripts
Save the following files from artifacts:
- `facebook_scraper.py` - Facebook scraper
- `instagram_scraper.py` - Instagram scraper
- `data_viewer.py` - Data viewer utility

#### Step 5: Configure Credentials

**For Facebook:**
Edit `facebook_scraper.py`:
```python
FACEBOOK_EMAIL = "your_email@example.com"
FACEBOOK_PASSWORD = "your_password"
SEARCH_TOPIC = "Jacques Chirac décès"
MAX_POSTS = 20
```

**For Instagram:**
Edit `instagram_scraper.py`:
```python
INSTAGRAM_USERNAME = "your_username"
INSTAGRAM_PASSWORD = "your_password"
HASHTAG = "jacqueschirac"
MAX_POSTS = 20
```

### Running the Scraper

#### Run Facebook Scraper
```cmd
python facebook_scraper.py
```

#### Run Instagram Scraper
```cmd
python instagram_scraper.py
```

#### View Scraped Data
```cmd
python data_viewer.py
```

### Data Storage Schema

#### MongoDB Collections

**Database:** `facebook_scraper` or `instagram_scraper`

**Collection:** `posts`

```json
{
  "_id": "unique_hash_id",
  "topic": "Jacques Chirac décès",
  "hashtag": "jacqueschirac",
  "scraped_at": "2025-10-19T12:00:00.000Z",
  "text": "Post content text...",
  "caption": "Instagram caption...",
  "post_url": "https://facebook.com/...",
  "author": "Author Name",
  "images": [
    "https://scontent.cdninstagram.com/..."
  ],
  "downloaded_images": [
    {
      "url": "https://...",
      "local_path": "scraped_images/post_id_hash.jpg"
    }
  ],
  "comments": [
    {
      "text": "Comment text here",
      "scraped_at": "2025-10-19T12:01:00.000Z"
    }
  ],
  "likes": "1.2K likes",
  "shares": 45
}
```

## Viewing Scraped Data

### Using MongoDB Compass (GUI)
1. Download MongoDB Compass
2. Connect: `mongodb://localhost:27017`
3. Database: `facebook_scraper` or `instagram_scraper`
4. Collection: `posts`

### Using MongoDB Shell
```bash
mongosh
use facebook_scraper
db.posts.find().pretty()
db.posts.countDocuments()

# Search by topic
db.posts.find({topic: "Jacques Chirac décès"})

# Count images
db.posts.aggregate([
  {$project: {imageCount: {$size: "$downloaded_images"}}}
])
```

### Using Python Data Viewer
```cmd
python data_viewer.py
```

Output:
```
================================================================================
SCRAPING STATISTICS
================================================================================
Total Posts: 20
Posts with Images: 18
Posts with Comments: 15
Total Images: 45
Total Comments: 127
================================================================================
```

## Advanced Configuration

### Headless Mode (Faster, No GUI)
```python
scraper = FacebookScraper(headless=True)
```

### Custom MongoDB URI
```python
scraper = FacebookScraper(
    mongodb_uri="mongodb://username:password@host:port/",
    db_name="my_custom_database"
)
```

### Adjust Scraping Parameters
```python
# More scrolls = more posts loaded
self._scroll_page(scrolls=10, scroll_pause=3.0)

# Scrape more posts
scrape_posts(topic, max_posts=50)

# More comments per post
for comment in comments[:20]:  # Change from 10 to 20
```

### Disable Image Loading (Faster)
```python
chrome_options.add_experimental_option(
    "prefs", 
    {"profile.managed_default_content_settings.images": 2}
)
```
## Important Notes

### ⚠️ Ethical Considerations
- **Educational purposes only**
- Respect platform Terms of Service
- Don't scrape personal/private data
- Respect rate limits
- Be mindful of privacy laws (GDPR, CCPA)
- Platforms may block automated access

### 🔒 Security
- Never commit credentials to version control
- Use environment variables for sensitive data
- Implement rate limiting
- Add user-agent rotation if needed

### 📝 Legal Disclaimer
This code is for educational and testing purposes. Users are responsible for ensuring compliance with applicable laws and platform terms of service.
