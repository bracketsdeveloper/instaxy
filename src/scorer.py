"""
Relevance scoring module for the Instagram Username Discovery Agent.
Scores discovered usernames based on keyword relevance.
"""

import re
import logging
from typing import List, Dict, Optional
from difflib import SequenceMatcher

logger = logging.getLogger(__name__)


class RelevanceScorer:
    """Scores Instagram usernames for relevance to search keywords."""
    
    SCORE_WEIGHTS = {
        "exact_username_match": 1.0,
        "partial_username_match": 0.6,
        "keyword_in_username": 0.4,
        "keyword_word_match": 0.3,
        "source_ranking_bonus": 0.1,
        "multiple_sources_bonus": 0.1,
        "high_mention_count_bonus": 0.05,
    }
    
    MIN_RELEVANCE_THRESHOLD = 0.0  # Keep all usernames, no filtering
    
    def __init__(self):
        """Initialize the relevance scorer."""
        self.scoring_history: Dict[str, float] = {}
    
    def score_username(
        self,
        username_data: Dict,
        keyword: str,
        source_rank: int = 0,
        max_rank: int = 50
    ) -> float:
        """
        Calculate relevance score for a username.
        All usernames are kept - score is for reference only.
        
        Args:
            username_data: Dictionary containing username info
            keyword: The search keyword
            source_rank: Ranking position in search results (0-based)
            max_rank: Maximum possible rank for normalization
            
        Returns:
            Relevance score between 0 and 1
        """
        score = 0.1  # Base score - all usernames get at least this
        username = username_data.get("instagram_username", "").lower()
        keyword_lower = keyword.lower()
        keyword_parts = self._extract_keywords(keyword_lower)
        
        username_clean = re.sub(r'[^a-z0-9]', '', username)
        
        # Check for keyword matches (bonus points)
        matched_parts = []
        for part in keyword_parts:
            if len(part) >= 3 and part in username_clean:
                matched_parts.append(part)
        
        # Fuzzy match bonus
        fuzzy_ratio = self._fuzzy_match(username, keyword_lower)
        if fuzzy_ratio > 0.8:
            score += self.SCORE_WEIGHTS["exact_username_match"]
        elif fuzzy_ratio > 0.5:
            score += self.SCORE_WEIGHTS["partial_username_match"]
        
        # Keyword match bonus
        if matched_parts:
            score += self.SCORE_WEIGHTS["keyword_in_username"] * len(matched_parts)
        
        # Position bonus
        if max_rank > 0:
            position_score = 1 - (source_rank / max_rank)
            score += position_score * self.SCORE_WEIGHTS["source_ranking_bonus"]
        
        # Multiple sources bonus
        source_count = username_data.get("source_count", 1)
        if source_count > 1:
            bonus = min(source_count / 5, 1.0) * self.SCORE_WEIGHTS["multiple_sources_bonus"]
            score += bonus
        
        # Mention count bonus
        mention_count = username_data.get("mention_count", 1)
        if mention_count > 2:
            bonus = min(mention_count / 10, 1.0) * self.SCORE_WEIGHTS["high_mention_count_bonus"]
            score += bonus
        
        final_score = min(score, 1.0)
        
        self.scoring_history[username] = final_score
        
        return final_score
    
    def _extract_keywords(self, text: str) -> List[str]:
        """Extract meaningful keywords from text."""
        words = re.findall(r'\b[a-z]+\b', text.lower())
        stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of'}
        return [w for w in words if w not in stop_words and len(w) > 2]
    
    def _fuzzy_match(self, s1: str, s2: str) -> float:
        """Calculate fuzzy match ratio between two strings."""
        s1_clean = re.sub(r'[^a-z0-9]', '', s1.lower())
        s2_clean = re.sub(r'[^a-z0-9]', '', s2.lower())
        return SequenceMatcher(None, s1_clean, s2_clean).ratio()
    
    def score_usernames(
        self,
        usernames: List[Dict],
        keyword: str
    ) -> List[Dict]:
        """
        Score a list of usernames for relevance and filter out irrelevant ones.
        
        Args:
            usernames: List of username dictionaries
            keyword: The search keyword
            
        Returns:
            List of relevant usernames with updated relevance scores
        """
        for i, username_data in enumerate(usernames):
            score = self.score_username(
                username_data,
                keyword,
                source_rank=i,
                max_rank=len(usernames)
            )
            username_data["relevance_score"] = score
        
        relevant_usernames = [
            u for u in usernames 
            if u.get("relevance_score", 0) >= self.MIN_RELEVANCE_THRESHOLD
        ]
        
        relevant_usernames.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)
        
        logger.info(f"Scored {len(usernames)} usernames, {len(relevant_usernames)} passed relevance threshold for keyword: {keyword}")
        return relevant_usernames
    
    def apply_bio_bonus(
        self,
        username_data: Dict,
        bio_text: Optional[str],
        keyword: str
    ) -> float:
        """
        Apply bonus score based on profile bio content.
        
        Args:
            username_data: Username dictionary
            bio_text: Profile bio text if available
            keyword: Search keyword
            
        Returns:
            Updated relevance score
        """
        current_score = username_data.get("relevance_score", 0.0)
        
        if not bio_text:
            return current_score
        
        keyword_parts = self._extract_keywords(keyword)
        bio_lower = bio_text.lower()
        
        bio_bonus = 0.0
        for part in keyword_parts:
            if part in bio_lower:
                bio_bonus += 0.1
        
        bio_bonus = min(bio_bonus, 0.3)
        
        updated_score = min(current_score + bio_bonus, 1.0)
        username_data["relevance_score"] = updated_score
        
        return updated_score
    
    def get_score_breakdown(self, username: str, keyword: str) -> Dict:
        """
        Get detailed score breakdown for debugging.
        
        Args:
            username: Instagram username
            keyword: Search keyword
            
        Returns:
            Dictionary with score component breakdown
        """
        breakdown = {
            "username": username,
            "keyword": keyword,
            "final_score": self.scoring_history.get(username, 0.0),
            "components": {}
        }
        
        username_lower = username.lower()
        keyword_lower = keyword.lower()
        keyword_parts = self._extract_keywords(keyword_lower)
        
        fuzzy_score = self._fuzzy_match(username_lower, keyword_lower)
        breakdown["components"]["fuzzy_match"] = fuzzy_score
        
        keyword_in_username = any(part in username_lower for part in keyword_parts)
        breakdown["components"]["keyword_in_username"] = keyword_in_username
        
        return breakdown
