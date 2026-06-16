from typing import List, Dict, Any
from neo4j import GraphDatabase

class Neo4jRelationshipManager:
    def __init__(self, uri: str = "bolt://localhost:7687", user: str = "neo4j", password: str = "password"):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self.driver.close()

    def create_agent_node(self, agent_id: str, name: str, faction: str = "independent") -> Dict[str, Any]:
        """Creates or updates an Agent node in the knowledge graph."""
        query = """
        MERGE (a:Agent {id: $agent_id})
        SET a.name = $name, a.faction = $faction, a.updated_at = timestamp()
        RETURN a
        """
        with self.driver.session() as session:
            result = session.run(query, agent_id=agent_id, name=name, faction=faction)
            record = result.single()
            return dict(record["a"]) if record else {}

    def create_location_node(self, location_id: str, name: str, world_id: str) -> Dict[str, Any]:
        """Creates or updates a Location node in the knowledge graph."""
        query = """
        MERGE (l:Location {id: $location_id})
        SET l.name = $name, l.world_id = $world_id, l.updated_at = timestamp()
        RETURN l
        """
        with self.driver.session() as session:
            result = session.run(query, location_id=location_id, name=name, world_id=world_id)
            record = result.single()
            return dict(record["l"]) if record else {}

    def create_relationship(
        self,
        from_id: str,
        to_id: str,
        rel_type: str,
        properties: Dict[str, Any] = None
    ):
        """Creates a directed relationship between two nodes (e.g., Agent -> Agent, Agent -> Location)."""
        # We dynamic check if they are Agent or Location nodes. For simplicity in Cypher, we merge match on id
        # Since ids are UUIDs or unique tags, we match by id property across any Node types.
        query = f"""
        MATCH (a {{id: $from_id}})
        MATCH (b {{id: $to_id}})
        MERGE (a)-[r:{rel_type}]->(b)
        SET r += $props, r.updated_at = timestamp()
        RETURN type(r)
        """
        props = properties or {}
        with self.driver.session() as session:
            session.run(query, from_id=from_id, to_id=to_id, props=props)

    def get_agent_relationships(self, agent_id: str) -> List[Dict[str, Any]]:
        """Retrieves all outgoing relationships and node data for a given Agent."""
        query = """
        MATCH (a:Agent {id: $agent_id})-[r]->(target)
        RETURN type(r) as relationship, properties(r) as rel_properties, 
               labels(target)[0] as target_label, properties(target) as target_properties
        """
        relationships = []
        with self.driver.session() as session:
            results = session.run(query, agent_id=agent_id)
            for record in results:
                relationships.append({
                    "relationship": record["relationship"],
                    "properties": record["rel_properties"],
                    "target_type": record["target_label"],
                    "target": record["target_properties"]
                })
        return relationships

    def create_faction_node(self, faction_id: str, name: str) -> Dict[str, Any]:
        """Creates or updates a Faction node in the knowledge graph."""
        query = """
        MERGE (f:Faction {id: $faction_id})
        SET f.name = $name, f.updated_at = timestamp()
        RETURN f
        """
        with self.driver.session() as session:
            result = session.run(query, faction_id=faction_id, name=name)
            record = result.single()
            return dict(record["f"]) if record else {}

    def set_diplomatic_relation(self, from_faction_id: str, to_faction_id: str, relation_type: str):
        """Sets a directed diplomatic relationship (e.g. ALLIED_WITH, AT_WAR_WITH) between two Factions."""
        query = f"""
        MATCH (a:Faction {{id: $from_id}})
        MATCH (b:Faction {{id: $to_id}})
        MERGE (a)-[r:{relation_type}]->(b)
        SET r.updated_at = timestamp()
        RETURN type(r)
        """
        with self.driver.session() as session:
            session.run(query, from_id=from_faction_id, to_id=to_faction_id)
