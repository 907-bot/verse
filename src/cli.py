import os
import sys
import json
import logging
from src.agent.graph import build_agent_graph
from src.database.neo4j_client import Neo4jRelationshipManager

# Suppress minor warnings for clean output
logging.getLogger("AgentNodes").setLevel(logging.WARNING)

ALDRIC_PROFILE = {
    "agent_id": "aldric_001",
    "name": "Aldric",
    "personality": {
        "backstory": "A retired royal guard who now runs the blacksmith shop in the quiet village of Oakhaven. He lost his family in a dragon attack years ago and holds a deep grudge.",
        "traits": {"courage": 0.85, "greed": 0.1, "loyalty": 0.9, "aggression": 0.3},
        "values": ["honor", "craftsmanship", "village safety"],
        "fears": ["dragons", "fire spells"]
    },
    "incoming_event": {},
    "memories": [],
    "relationships": [],
    "reasoning": "",
    "goals": [
        {"goal": "Keep the village safe from threats", "priority": 0.9},
        {"goal": "Forge the legendary Dawnbreaker sword", "priority": 0.7}
    ],
    "action": {}
}

def seed_database():
    """Seed Neo4j database with initial relationships for Aldric."""
    try:
        neo4j_mgr = Neo4jRelationshipManager()
        # Seed Aldric
        neo4j_mgr.create_agent_node("aldric_001", "Aldric", "Oakhaven Blacksmiths")
        # Seed Sarah (Mage)
        neo4j_mgr.create_agent_node("sarah_002", "Sarah", "Mages Guild")
        # Seed Location
        neo4j_mgr.create_location_node("loc_tavern", "The Golden Keg Tavern", "world_alpha")
        
        # Create relationships
        neo4j_mgr.create_relationship("aldric_001", "sarah_002", "KNOWS", {"trust": 0.7, "relation": "friend"})
        neo4j_mgr.create_relationship("aldric_001", "loc_tavern", "LIVES_NEAR")
        
        neo4j_mgr.close()
        print("\n✨ Seeded Neo4j relationships successfully.")
    except Exception as e:
        print(f"\n⚠️ Database seeding skipped: {e}")

def main():
    print("=" * 60)
    print("🌌 OmniVerse-X: Core Agent Framework Local CLI Playground")
    print("=" * 60)
    
    seed_database()
    
    print("\nCompiling cognitive graph...")
    graph = build_agent_graph()
    print("Graph compiled successfully. Agent 'Aldric' is initialized!")
    
    agent_state = ALDRIC_PROFILE.copy()
    
    while True:
        print("\n" + "-" * 50)
        print("OPTIONS:")
        print("  1. Trigger World Event")
        print("  2. Inspect Agent Profile (Goals, Personality)")
        print("  3. Exit")
        choice = input("Select an option (1-3): ").strip()
        
        if choice == "3":
            print("\nExiting CLI playground. Goodbye!")
            break
            
        elif choice == "2":
            print(f"\n=== {agent_state['name']}'s Current Profile ===")
            print(f"Backstory: {agent_state['personality']['backstory']}")
            print("Current Goals:")
            for g in agent_state["goals"]:
                print(f"  - {g['goal']} (Priority: {g['priority']})")
                
        elif choice == "1":
            event_type = input("\nEnter Event Type (e.g., stranger_spotted, dragon_roar, greeting): ").strip()
            if not event_type:
                continue
                
            description = input("Enter Event Details: ").strip()
            
            # Form incoming event payload
            agent_state["incoming_event"] = {
                "event_type": event_type,
                "event_data": {"description": description},
                "world_context": {
                    "location": "loc_tavern",
                    "time_of_day": "evening"
                }
            }
            
            print(f"\n🚀 Running Agent decision cycle for {agent_state['name']}...")
            try:
                # Invoke the LangGraph workflow
                output_state = graph.invoke(agent_state)
                
                # Update agent local goals for persistence/evolution
                agent_state["goals"] = output_state.get("goals", agent_state["goals"])
                
                print(f"\n🧠 === DECISION RESULTS ===")
                print(f"1. MEMORIES RECALLED:")
                if output_state.get("memories"):
                    for m in output_state["memories"]:
                        print(f"   • {m}")
                else:
                    print("   • None")
                    
                print(f"\n2. RELATIONSHIPS FETCHED:")
                if output_state.get("relationships"):
                    for r in output_state["relationships"]:
                        print(f"   • {r}")
                else:
                    print("   • None")
                    
                print(f"\n3. INTERNAL MONOLOGUE/REASONING:")
                print(f"   \"{output_state.get('reasoning', '')}\"")
                
                print(f"\n4. CHOSEN ACTION:")
                action = output_state.get("action", {})
                print(f"   Type: {action.get('type')}")
                print(f"   Payload: {json.dumps(action.get('parameters', {}))}")
                
                print(f"\n5. EVOLVED GOALS:")
                for g in agent_state["goals"]:
                    print(f"   • {g['goal']} (Priority: {g['priority']})")
                    
            except Exception as e:
                print(f"\n❌ Error during cycle execution: {e}")

if __name__ == "__main__":
    main()
