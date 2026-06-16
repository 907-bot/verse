import time
import json
from src.agent.graph import build_agent_graph
from src.cli import ALDRIC_PROFILE, seed_database

def test_memory_loop():
    print("=== Seeding relationships in Neo4j ===")
    seed_database()
    
    print("\n=== Compiling graph ===")
    graph = build_agent_graph()
    
    state = ALDRIC_PROFILE.copy()
    
    # First loop: User greets Aldric and tells him about an event
    print("\n=== Cycle 1: Inform Aldric about a suspicious dragon sighting ===")
    state["incoming_event"] = {
        "event_type": "rumor_shared",
        "event_data": {
            "description": "A dark shadow was spotted flying over the Whispering Mountains to the north."
        },
        "world_context": {
            "location": "loc_tavern",
            "time_of_day": "evening"
        }
    }
    
    print("Invoking graph cycle 1...")
    result_1 = graph.invoke(state)
    
    print(f"Aldric's Monologue: '{result_1.get('reasoning')}'")
    print(f"Aldric's Action: {result_1.get('action')}")
    
    # Store goals for next step
    state["goals"] = result_1.get("goals")
    
    # Sleep to allow memory indexing in Qdrant (usually instantaneous, but safe)
    time.sleep(1)
    
    # Second loop: Ask Aldric what he heard or about the Whispering Mountains
    print("\n=== Cycle 2: Ask Aldric about the Whispering Mountains ===")
    state["incoming_event"] = {
        "event_type": "user_inquiry",
        "event_data": {
            "description": "Have you seen or heard anything unusual about the mountains recently?"
        },
        "world_context": {
            "location": "loc_tavern",
            "time_of_day": "night"
        }
    }
    
    print("Invoking graph cycle 2...")
    result_2 = graph.invoke(state)
    
    print("\n=== Memories Recalled in Cycle 2 ===")
    for m in result_2.get("memories", []):
        print(f" - {m}")
        
    print(f"\nAldric's Monologue: '{result_2.get('reasoning')}'")
    print(f"Aldric's Action: {result_2.get('action')}")
    
    # Verify that the memory from Cycle 1 was recalled in Cycle 2
    recalled = False
    for m in result_2.get("memories", []):
        if "Whispering Mountains" in m or "shadow" in m or "flying" in m or "rumor" in m or "Event: rumor_shared" in m:
            recalled = True
            break
            
    if recalled:
        print("\n✅ SUCCESS: Aldric successfully recalled the rumor from Cycle 1 using vector memory!")
    else:
        print("\n❌ FAILURE: Aldric did not recall the rumor from Cycle 1.")

if __name__ == "__main__":
    test_memory_loop()
