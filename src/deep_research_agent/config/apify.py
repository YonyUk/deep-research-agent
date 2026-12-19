from .base import AppBaseSettings


class ApifySettings(AppBaseSettings):
    apify_api_token: str = ""
    apify_user_id: str = ""
    reddit_apify_actor_id: str = ""
    twitter_apify_actor_id: str = ""
    google_news_apify_actor_id: str = ""
    google_search_apify_actor_id: str = ""
    youtube_transcript_apify_actor_id: str = ""
    youtube_search_apify_actor_id: str = ""
    linkedin_apify_actor_id: str = ""
    web_fetcher_apify_actor_id: str = ""


apify_settings = ApifySettings()
