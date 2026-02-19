from neo4j import GraphDatabase

class Neo4jManager:
    def __init__(self, uri, user, password):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self.driver.close()

    def ingest_hierarchy(self, ticker, period, relationships):
        """
        relationships: list of dicts with {parent, child, order, coding}
        """
        with self.driver.session() as session:
            session.execute_write(self._create_hierarchy, ticker, period, relationships)

    @staticmethod
    def _create_hierarchy(tx, ticker, period, relationships):
        query = """
        MERGE (f:Filing {ticker: $ticker, period: $period})
        WITH f
        UNWIND $rels AS rel
        MERGE (p:Concept {tag: rel.parent})
        MERGE (c:Concept {tag: rel.child})
        MERGE (p)-[r:PARENT_OF {order: rel.order, coding: rel.coding, period: $period}]->(c)
        """
        tx.run(query, ticker=ticker, period=period, rels=relationships)