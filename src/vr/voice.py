import re
import json
import logging
from typing import Dict, Any
from src.agent.config import get_llm

logger = logging.getLogger("VoiceCommandProcessor")

class VoiceCommandProcessor:
    def __init__(self):
        pass

    def process_transcript(self, transcript: str) -> Dict[str, Any]:
        """Parses a voice transcript into a structured action command. Attempts LLM first, with a regex fallback."""
        transcript_clean = transcript.strip().lower()
        if not transcript_clean:
            return {"action": "unknown", "error": "Empty transcript"}

        # Attempt LLM processing
        try:
            llm = get_llm()
            prompt = (
                "You are a voice command parser for a simulation. "
                "Parse the following transcript into a structured JSON command:\n"
                f"\"{transcript}\"\n\n"
                "Supported actions and parameters:\n"
                "1. Spawn an object:\n"
                "   - Action: \"spawn\"\n"
                "   - Parameters: \"type\" (e.g., \"building\", \"asset\", \"npc\", \"portal\"), \"style\" (e.g., \"medieval\", \"cyberpunk\", \"sci-fi\")\n"
                "   Example: \"spawn a medieval building\" -> {\"action\": \"spawn\", \"type\": \"building\", \"style\": \"medieval\"}\n\n"
                "2. Tick/advance the simulation:\n"
                "   - Action: \"tick\"\n"
                "   Example: \"advance the simulation\" -> {\"action\": \"tick\"}\n\n"
                "3. Query status/info:\n"
                "   - Action: \"status\"\n"
                "   Example: \"report faction status\" -> {\"action\": \"status\"}\n\n"
                "Respond ONLY with a valid JSON block. Do not write explanations or conversational text."
            )
            # Invoke LLM
            response = llm.invoke(prompt)
            content = response.content if hasattr(response, "content") else str(response)
            
            # Clean up potential markdown formatting in response
            content_cleaned = content.strip()
            if content_cleaned.startswith("```"):
                # strip opening ```json or ```
                content_cleaned = re.sub(r"^```(?:json)?", "", content_cleaned)
                # strip closing ```
                content_cleaned = re.sub(r"```$", "", content_cleaned).strip()
            
            parsed = json.loads(content_cleaned)
            # Validate format
            if isinstance(parsed, dict) and "action" in parsed:
                logger.info(f"LLM successfully parsed voice transcript: {parsed}")
                return parsed
        except Exception as e:
            logger.warning(f"LLM voice parsing failed or timed out: {e}. Falling back to regex parser.")

        # Fallback Regex Parser
        return self._regex_parse(transcript_clean)

    def _regex_parse(self, transcript: str) -> Dict[str, Any]:
        """Regex-based fallback voice command parser."""
        # 1. Check for spawn command
        if "spawn" in transcript or "create" in transcript:
            # Detect style
            style = "default"
            styles = ["medieval", "cyberpunk", "sci-fi", "futuristic", "fantasy", "modern", "gothic", "roman"]
            for s in styles:
                if s in transcript:
                    style = s
                    break
            
            # Detect type
            obj_type = "building"
            types = ["building", "asset", "npc", "portal", "character"]
            for t in types:
                if t in transcript:
                    obj_type = t
                    break
            
            return {
                "action": "spawn",
                "type": obj_type,
                "style": style
            }

        # 2. Check for tick command
        if any(w in transcript for w in ["tick", "advance", "step", "simulate", "run", "forward"]):
            return {"action": "tick"}

        # 3. Check for status/report command
        if any(w in transcript for w in ["status", "report", "tell me about", "faction", "show", "query", "info"]):
            return {"action": "status"}

        return {
            "action": "unknown",
            "transcript": transcript
        }
