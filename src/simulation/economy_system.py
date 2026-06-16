from typing import Dict, Any, List

class EconomySystem:
    """Simulates a dynamic supply-and-demand market economy adjusting prices based on stockpiles."""
    
    def __init__(self):
        self.base_prices = {
            "wood": 10.0,
            "iron": 45.0,
            "food": 15.0,
            "water": 5.0
        }
        self.current_prices = self.base_prices.copy()
        
        # Target stockpile levels for reference price calculation
        self.target_stockpiles = {
            "wood": 500.0,
            "iron": 150.0,
            "food": 400.0,
            "water": 1000.0
        }
        
        self.transaction_ledger: List[Dict[str, Any]] = []

    def tick(self, current_stockpiles: Dict[str, float]) -> Dict[str, Any]:
        """Adjusts commodity prices based on stockpile levels relative to targets."""
        for commodity, base_price in self.base_prices.items():
            stock = current_stockpiles.get(commodity, 1.0)
            target = self.target_stockpiles.get(commodity, 1.0)
            
            # Avoid division by zero
            if stock <= 0:
                stock = 0.1
                
            # Price is inversely proportional to supply
            supply_ratio = target / stock
            new_price = base_price * supply_ratio
            
            # Clamp prices to reasonable bounds (0.3x to 5.0x of base price)
            min_price = base_price * 0.3
            max_price = base_price * 5.0
            self.current_prices[commodity] = round(
                max(min_price, min(max_price, new_price)), 2
            )
            
        return self.get_state()

    def record_transaction(self, buyer_id: str, seller_id: str, commodity: str, quantity: float, price_per_unit: float):
        """Records a market transaction in the ledger."""
        self.transaction_ledger.append({
            "buyer_id": buyer_id,
            "seller_id": seller_id,
            "commodity": commodity,
            "quantity": quantity,
            "price_per_unit": price_per_unit,
            "total_value": round(quantity * price_per_unit, 2)
        })
        # Keep ledger size capped to prevent memory bloat
        if len(self.transaction_ledger) > 100:
            self.transaction_ledger.pop(0)

    def get_state(self) -> Dict[str, Any]:
        return {
            "prices": self.current_prices.copy(),
            "ledger_size": len(self.transaction_ledger)
        }
