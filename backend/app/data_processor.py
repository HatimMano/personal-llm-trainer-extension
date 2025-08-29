import re
import spacy
from transformers import AutoTokenizer
from typing import List, Dict, Any, Tuple, Optional
from dataclasses import dataclass
import numpy as np
from bs4 import BeautifulSoup
import trafilatura
import datetime

@dataclass
class ProcessedData:
    content: str
    tokens: List[str]
    token_count: int
    entities: List[Dict[str, str]]
    keywords: List[str]
    summary: str
    is_valid: bool
    validation_error: Optional[str] = None
    metadata: Dict[str, Any] = None

class DataProcessor:
    def __init__(self):
        self.nlp = spacy.load("en_core_web_sm")
        self.tokenizer = AutoTokenizer.from_pretrained("bert-base-uncased")
        self.min_token_count = 50
        self.max_token_count = 10000
        
    async def process_content(
        self, 
        content: str, 
        url: str, 
        metadata: Dict[str, Any]
    ) -> ProcessedData:
        """
        Process and validate web content
        """
        # Clean HTML if present
        cleaned_content = self._clean_html(content)
        
        # Extract main content using trafilatura
        extracted = trafilatura.extract(
            cleaned_content,
            include_comments=False,
            include_tables=True,
            deduplicate=True
        )
        
        if extracted:
            cleaned_content = extracted
        
        # Tokenize
        tokens = self.tokenizer.tokenize(cleaned_content)
        token_count = len(tokens)
        
        # Validate token count
        if token_count < self.min_token_count:
            return ProcessedData(
                content=cleaned_content,
                tokens=tokens,
                token_count=token_count,
                entities=[],
                keywords=[],
                summary="",
                is_valid=False,
                validation_error="Content too short"
            )
        
        if token_count > self.max_token_count:
            # Truncate if too long
            cleaned_content = self.tokenizer.decode(
                self.tokenizer.encode(cleaned_content)[:self.max_token_count]
            )
            tokens = tokens[:self.max_token_count]
            token_count = self.max_token_count
        
        # NLP processing
        doc = self.nlp(cleaned_content[:1000000])  # Limit for spacy
        
        # Extract entities
        entities = [
            {"text": ent.text, "label": ent.label_}
            for ent in doc.ents
        ]
        
        # Extract keywords (simple TF-IDF approach)
        keywords = self._extract_keywords(doc)
        
        # Generate summary
        summary = self._generate_summary(cleaned_content)
        
        return ProcessedData(
            content=cleaned_content,
            tokens=tokens,
            token_count=token_count,
            entities=entities,
            keywords=keywords,
            summary=summary,
            is_valid=True,
            metadata={
                **metadata,
                "url": url,
                "processing_timestamp": datetime.utcnow().isoformat()
            }
        )
    
    async def generate_dataset(
        self, 
        processed_data: ProcessedData,
        user_id: str
    ) -> Dict[str, Any]:
        """
        Generate training dataset from processed data
        """
        # Create Q&A pairs for training
        qa_pairs = await self._generate_qa_pairs(processed_data)
        
        # Create instruction-following examples
        instructions = await self._generate_instructions(processed_data)
        
        # Format for 1-bit LLM training
        dataset = {
            "user_id": user_id,
            "source_url": processed_data.metadata.get("url"),
            "timestamp": datetime.utcnow().isoformat(),
            "data": {
                "qa_pairs": qa_pairs,
                "instructions": instructions,
                "raw_text": processed_data.content,
                "metadata": {
                    "token_count": processed_data.token_count,
                    "entity_count": len(processed_data.entities),
                    "keyword_count": len(processed_data.keywords)
                }
            }
        }
        
        return dataset
    
    def _clean_html(self, content: str) -> str:
        """Remove HTML tags and clean text"""
        if '<' in content and '>' in content:
            soup = BeautifulSoup(content, 'html.parser')
            return soup.get_text(separator=' ', strip=True)
        return content
    
    def _extract_keywords(self, doc, top_n: int = 10) -> List[str]:
        """Extract keywords using simple frequency analysis"""
        # Filter tokens
        tokens = [
            token.lemma_.lower() for token in doc
            if not token.is_stop and not token.is_punct and len(token.text) > 2
        ]
        
        # Count frequencies
        from collections import Counter
        freq = Counter(tokens)
        
        return [word for word, _ in freq.most_common(top_n)]
    
    def _generate_summary(self, content: str, max_length: int = 200) -> str:
        """Generate a simple extractive summary"""
        sentences = content.split('.')[:5]  # First 5 sentences
        summary = '. '.join(sentences)
        
        if len(summary) > max_length:
            summary = summary[:max_length] + '...'
        
        return summary
    
    async def _generate_qa_pairs(
        self, 
        processed_data: ProcessedData
    ) -> List[Dict[str, str]]:
        """Generate Q&A pairs for training"""
        qa_pairs = []
        
        # Generate questions based on entities
        for entity in processed_data.entities[:5]:
            qa_pairs.append({
                "question": f"What is {entity['text']}?",
                "answer": self._extract_context(
                    processed_data.content, 
                    entity['text']
                ),
                "type": "entity_based"
            })
        
        # Generate questions based on keywords
        for keyword in processed_data.keywords[:5]:
            qa_pairs.append({
                "question": f"Tell me about {keyword}",
                "answer": self._extract_context(
                    processed_data.content, 
                    keyword
                ),
                "type": "keyword_based"
            })
        
        return qa_pairs
    
    async def _generate_instructions(
        self, 
        processed_data: ProcessedData
    ) -> List[Dict[str, str]]:
        """Generate instruction-following examples"""
        instructions = [
            {
                "instruction": "Summarize this content",
                "input": processed_data.content[:500],
                "output": processed_data.summary
            },
            {
                "instruction": "List the main topics discussed",
                "input": processed_data.content[:500],
                "output": ", ".join(processed_data.keywords)
            }
        ]
        
        return instructions
    
    def _extract_context(self, text: str, term: str, window: int = 100) -> str:
        """Extract context around a term"""
        index = text.lower().find(term.lower())
        if index == -1:
            return f"Information about {term} from the provided content."
        
        start = max(0, index - window)
        end = min(len(text), index + len(term) + window)
        
        context = text[start:end]
        if start > 0:
            context = "..." + context
        if end < len(text):
            context = context + "..."
        
        return context