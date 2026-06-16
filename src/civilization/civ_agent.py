import json
import logging
from typing import Dict, Any, List, Optional
from src.agent.config import get_llm

logger = logging.getLogger("CivilizationAgent")

class CivilizationCabinet:
    """Manages the decision-making cycles of a Faction's Cabinet sub-agents (Government, Science, Trade, Military)."""
    
    def __init__(self, faction_id: str, faction_name: str):
        self.faction_id = faction_id
        self.faction_name = faction_name

    def execute_science_council(self, current_state: Dict[str, Any], research_options: List[str]) -> Dict[str, Any]:
        """Science Agent decides what technology to research next."""
        prompt = f"""You are the Grand Scholar (Science Agent) for the faction '{self.faction_name}'.
You must choose the next research priority from the available options.

Faction State:
- Tech Level: {current_state.get('tech_level', 1)}
- Unlocked Technologies: {json.dumps(current_state.get('unlocked_techs', []))}
- Available to Research: {json.dumps(research_options)}
- Current Treasury: {current_state.get('treasury', 0)} gold

Decide:
1. Which technology from 'Available to Research' to prioritize.
2. Scientific reasoning for this choice in 2 sentences.

Return ONLY a valid JSON object. Do not include markdown code block syntax.
JSON Structure:
{{
  "chosen_tech": "tech_id",
  "reasoning": "description of why this technology was chosen"
}}"""
        
        try:
            llm = get_llm()
            response = llm.invoke(prompt)
            content = response.content.strip()
            if content.startswith("```json"):
                content = content.replace("```json", "", 1)
            if content.endswith("```"):
                content = content[:-3]
            decision = json.loads(content.strip())
            logger.info(f"[{self.faction_name} - Science Agent] Decided to research: {decision.get('chosen_tech')}")
            return decision
        except Exception as e:
            logger.error(f"Science Agent LLM call failed: {e}. Falling back to default choice.")
            # Default fallback rule
            default_tech = research_options[0] if research_options else None
            return {
                "chosen_tech": default_tech,
                "reasoning": "Selecting default fallback research to ensure progress."
            }

    def execute_government_council(self, current_state: Dict[str, Any]) -> Dict[str, Any]:
        """Government Agent decides tax rates and handles public laws."""
        prompt = f"""You are the Chancellor (Government Agent) for the faction '{self.faction_name}'.
You must set tax rates and allocate funding for public works.

Faction State:
- Treasury: {current_state.get('treasury', 0)} gold
- Active Laws: {json.dumps(current_state.get('laws', {}))}
- Cities: {json.dumps(current_state.get('cities', []))}

Decide:
1. Tax Rate (float between 0.05 (5%) and 0.30 (30%)).
2. Law modifications (e.g. modify security stance, prioritize agriculture).
3. Strategic reasoning.

Return ONLY a valid JSON object. Do not include markdown code block syntax.
JSON Structure:
{{
  "tax_rate": 0.15,
  "laws": {{
    "prioritize": "security / agriculture / trade",
    "frugal_mode": true
  }},
  "reasoning": "chancellor's speech to the faction"
}}"""

        try:
            llm = get_llm()
            response = llm.invoke(prompt)
            content = response.content.strip()
            if content.startswith("```json"):
                content = content.replace("```json", "", 1)
            if content.endswith("```"):
                content = content[:-3]
            decision = json.loads(content.strip())
            logger.info(f"[{self.faction_name} - Government Agent] Set tax rate to: {decision.get('tax_rate')}")
            return decision
        except Exception as e:
            logger.error(f"Government Agent LLM call failed: {e}. Falling back to default governance.")
            return {
                "tax_rate": 0.10,
                "laws": {"prioritize": "agriculture", "frugal_mode": False},
                "reasoning": "Maintaining standard moderate tax rates for peace."
            }

    def execute_trade_council(self, current_state: Dict[str, Any], global_markets: Dict[str, Any]) -> Dict[str, Any]:
        """Trade Agent directs trade priorities based on stockpile shortages."""
        prompt = f"""You are the Master of Commerce (Trade Agent) for faction '{self.faction_name}'.
Decide marketplace priorities based on stockpiles and prices.

Faction State:
- Cities Stockpiles: {json.dumps(current_state.get('cities', []))}
- Market Prices: {json.dumps(global_markets)}

Decide:
1. Export priorities (which excess resources to sell).
2. Import priorities (which scarce resources to buy).

Return ONLY a valid JSON object. Do not include markdown code block syntax.
JSON Structure:
{{
  "export": ["wood", "iron"],
  "import": ["food"],
  "reasoning": "market analysis monologue"
}}"""
        try:
            llm = get_llm()
            response = llm.invoke(prompt)
            content = response.content.strip()
            if content.startswith("```json"):
                content = content.replace("```json", "", 1)
            if content.endswith("```"):
                content = content[:-3]
            decision = json.loads(content.strip())
            logger.info(f"[{self.faction_name} - Trade Agent] Exporting: {decision.get('export')} | Importing: {decision.get('import')}")
            return decision
        except Exception as e:
            logger.error(f"Trade Agent LLM call failed: {e}. Falling back to default trade policy.")
            return {
                "export": ["wood"],
                "import": ["iron"],
                "reasoning": "Export wood stockpiles and acquire iron metal."
            }

    def execute_military_council(self, current_state: Dict[str, Any], relationships: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Military Agent assesses threat level and updates military stance."""
        prompt = f"""You are the General (Military Agent) for faction '{self.faction_name}'.
Set military stances based on borders and diplomacy.

Faction State:
- Treasury: {current_state.get('treasury', 0)} gold
- Diplomatic relations: {json.dumps(relationships)}

Decide:
1. Defense budget allotment (gold amount, must be less than half of current treasury).
2. Stance: 'passive', 'defensive', or 'aggressive'.

Return ONLY a valid JSON object. Do not include markdown code block syntax.
JSON Structure:
{{
  "defense_budget": 50,
  "stance": "defensive",
  "reasoning": "threat intelligence briefing"
}}"""
        try:
            llm = get_llm()
            response = llm.invoke(prompt)
            content = response.content.strip()
            if content.startswith("```json"):
                content = content.replace("```json", "", 1)
            if content.endswith("```"):
                content = content[:-3]
            decision = json.loads(content.strip())
            logger.info(f"[{self.faction_name} - Military Agent] Set stance to: {decision.get('stance')}")
            return decision
        except Exception as e:
            logger.error(f"Military Agent LLM call failed: {e}. Falling back to defensive.")
            return {
                "defense_budget": min(100, int(current_state.get('treasury', 0) * 0.1)),
                "stance": "defensive",
                "reasoning": "Maintaining perimeter defense walls and guards."
            }
