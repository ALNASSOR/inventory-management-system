"""
Data Structures & Algorithms Implementation for Supermarket Inventory
- Dictionary for O(1) product lookup
- Stack for undo operations  
- Queue for expiry alerts
- Sorting algorithms
- Search algorithms with typo handling
"""
import json
from datetime import datetime, timedelta
from collections import deque
import heapq

class InventorySystem:
    """Main inventory system using DSA concepts"""
    
    def __init__(self):
        # DSA 1: DICTIONARY for O(1) product lookup
        self.products = {}  # {product_id: product_object}
        
        # DSA 2: STACK for undo operations
        self.undo_stack = []  # LIFO for undo
        
        # DSA 3: QUEUE for expiry alerts (FIFO)
        self.expiry_queue = deque()
        
        # DSA 4: MIN-HEAP for priority expiry tracking
        self.expiry_heap = []
        
        # Track batches for same product with different expiry
        self.batches = {}  # {product_id: [batch1, batch2]}
        
        # Search optimization
        self.search_index = {}  # For faster searching
        self.build_search_index()
        
    def add_product(self, product_id, name, price, quantity, expiry_date, location=None, location_desc=None):
        """
        Add product with batch support
        Returns: ("NEW_PRODUCT" or "NEW_BATCH" or "RESTOCK", product_data)
        """
        today = datetime.now().strftime("%Y-%m-%d")
        
        # Check if product exists
        if product_id in self.products:
            product = self.products[product_id]
            
            # Check if batch with same expiry exists
            if product_id in self.batches:
                for batch in self.batches[product_id]:
                    if batch['expiry_date'] == expiry_date:
                        # RESTOCK existing batch
                        batch['quantity'] += quantity
                        batch['last_updated'] = today
                        
                        # Update expiry heap
                        self.update_expiry_heap(product_id, expiry_date)
                        
                        return "RESTOCK", {
                            'product_id': product_id,
                            'name': name,
                            'total_stock': self.get_total_stock(product_id),
                            'batch_expiry': expiry_date,
                            'batch_quantity': batch['quantity']
                        }
            
            # NEW BATCH (same product, different expiry)
            if product_id not in self.batches:
                self.batches[product_id] = []
            
            new_batch = {
                'batch_id': f"{product_id}-{expiry_date}-{len(self.batches[product_id]) + 1}",
                'expiry_date': expiry_date,
                'quantity': quantity,
                'added_date': today,
                'last_updated': today
            }
            
            self.batches[product_id].append(new_batch)
            self.batches[product_id].sort(key=lambda x: x['expiry_date'])  # Sort by expiry
            
            # Add to expiry heap
            heapq.heappush(self.expiry_heap, (expiry_date, product_id, new_batch['batch_id']))
            
            return "NEW_BATCH", {
                'product_id': product_id,
                'name': name,
                'batch_expiry': expiry_date,
                'batch_quantity': quantity,
                'total_batches': len(self.batches[product_id])
            }
        
        else:
            # NEW PRODUCT with first batch
            product = {
                'product_id': product_id,
                'name': name,
                'price': price,
                'location': location,
                'location_desc': location_desc,
                'added_date': today,
                'last_updated': today
            }
            
            self.products[product_id] = product
            
            # Create first batch
            self.batches[product_id] = [{
                'batch_id': f"{product_id}-{expiry_date}-1",
                'expiry_date': expiry_date,
                'quantity': quantity,
                'added_date': today,
                'last_updated': today
            }]
            
            # Add to expiry heap
            heapq.heappush(self.expiry_heap, (expiry_date, product_id, self.batches[product_id][0]['batch_id']))
            
            # Update search index
            self.update_search_index(product_id, name, location)
            
            return "NEW_PRODUCT", {
                'product_id': product_id,
                'name': name,
                'price': price,
                'first_batch_expiry': expiry_date,
                'first_batch_quantity': quantity
            }
    
    def delete_product(self, product_id):
        """Delete product - pushes to undo stack (DSA: STACK)"""
        if product_id in self.products:
            # Save to undo stack before deleting
            product_data = {
                'product': self.products[product_id].copy(),
                'batches': self.batches.get(product_id, []).copy(),
                'deleted_at': datetime.now().isoformat()
            }
            
            # Push to STACK (LIFO)
            self.undo_stack.append(product_data)
            
            # Remove from data structures
            del self.products[product_id]
            if product_id in self.batches:
                del self.batches[product_id]
            
            # Remove from expiry heap
            self.expiry_heap = [item for item in self.expiry_heap if item[1] != product_id]
            heapq.heapify(self.expiry_heap)
            
            # Remove from search index
            self.remove_from_search_index(product_id)
            
            return True, f"Product {product_id} deleted"
        
        return False, "Product not found"
    
    def undo_delete(self):
        """Undo last delete operation (DSA: STACK pop)"""
        if self.undo_stack:
            # POP from STACK (LIFO)
            last_deleted = self.undo_stack.pop()
            
            # Restore product
            product = last_deleted['product']
            product_id = product['product_id']
            
            self.products[product_id] = product
            self.batches[product_id] = last_deleted['batches']
            
            # Restore to expiry heap
            for batch in last_deleted['batches']:
                heapq.heappush(self.expiry_heap, (batch['expiry_date'], product_id, batch['batch_id']))
            
            # Restore to search index
            self.update_search_index(product_id, product['name'], product['location'])
            
            return True, f"Restored {product['name']}"
        
        return False, "Nothing to undo"
    
    def sell_product(self, product_id, quantity):
        """Sell product using FIFO on batches (earliest expiry first)"""
        if product_id not in self.products or product_id not in self.batches:
            return False, "Product not found"
        
        total_available = self.get_total_stock(product_id)
        if quantity > total_available:
            return False, f"Insufficient stock. Available: {total_available}"
        
        # FIFO: Sort batches by expiry date
        sorted_batches = sorted(self.batches[product_id], key=lambda x: x['expiry_date'])
        
        remaining_quantity = quantity
        sales_report = []
        
        for batch in sorted_batches:
            if remaining_quantity <= 0:
                break
            
            if batch['quantity'] > 0:
                sell_from_batch = min(remaining_quantity, batch['quantity'])
                batch['quantity'] -= sell_from_batch
                remaining_quantity -= sell_from_batch
                
                sales_report.append({
                    'batch_id': batch['batch_id'],
                    'expiry_date': batch['expiry_date'],
                    'quantity_sold': sell_from_batch,
                    'remaining_in_batch': batch['quantity']
                })
        
        # Remove empty batches
        self.batches[product_id] = [b for b in self.batches[product_id] if b['quantity'] > 0]
        
        # If all batches empty, remove product
        if not self.batches[product_id]:
            self.delete_product(product_id)
            return True, {
                'message': f"Sold {quantity} units. Product removed (no stock left).",
                'sales_report': sales_report
            }
        
        return True, {
            'message': f"Sold {quantity} units successfully",
            'sales_report': sales_report,
            'remaining_stock': self.get_total_stock(product_id)
        }
    
    def search_products(self, query):
        """
        Smart search with typo handling and multiple algorithms
        DSA: Search algorithms with O(1) dictionary lookup
        """
        query = query.lower().strip()
        
        # Algorithm 1: Exact ID match (O(1) dictionary lookup)
        if query in self.products:
            product = self.products[query]
            batches = self.batches.get(query, [])
            return [{
                'product': product,
                'batches': batches,
                'total_stock': self.get_total_stock(query),
                'match_type': 'exact_id'
            }]
        
        results = []
        
        # Algorithm 2: Name search with typo tolerance
        for product_id, product in self.products.items():
            product_name = product['name'].lower()
            
            # Direct substring match
            if query in product_name:
                results.append({
                    'product': product,
                    'batches': self.batches.get(product_id, []),
                    'total_stock': self.get_total_stock(product_id),
                    'match_type': 'name_substring',
                    'score': 1.0
                })
                continue
            
            # Algorithm 3: Fuzzy matching for common typos
            if self.fuzzy_match(query, product_name):
                results.append({
                    'product': product,
                    'batches': self.batches.get(product_id, []),
                    'total_stock': self.get_total_stock(product_id),
                    'match_type': 'fuzzy_name',
                    'score': 0.8
                })
                continue
            
            # Algorithm 4: Location search
            if product['location'] and query in product['location'].lower():
                results.append({
                    'product': product,
                    'batches': self.batches.get(product_id, []),
                    'total_stock': self.get_total_stock(product_id),
                    'match_type': 'location',
                    'score': 0.6
                })
        
        # Algorithm 5: Sort results by relevance score
        results.sort(key=lambda x: x.get('score', 0), reverse=True)
        
        return results
    
    def fuzzy_match(self, query, product_name):
        """Fuzzy matching for common supermarket typos"""
        common_typos = {
            'swetes': ['sweets', 'candies', 'chocolate'],
            'choclate': ['chocolate'],
            'bred': ['bread'],
            'milke': ['milk'],
            'tamatos': ['tomatoes'],
            'potatos': ['potatoes'],
            'letuce': ['lettuce'],
            'oninos': ['onions'],
            'pasta sause': ['pasta sauce'],
            'biskets': ['biscuits'],
            'cereel': ['cereal'],
            'yogert': ['yogurt']
        }
        
        if query in common_typos:
            for correct_word in common_typos[query]:
                if correct_word in product_name:
                    return True
        
        # Simple Levenshtein distance approximation
        if len(query) > 3 and len(product_name) > 3:
            # Check if strings are similar (common misspellings)
            if self.levenshtein_similarity(query, product_name) > 0.7:
                return True
        
        return False
    
    def levenshtein_similarity(self, s1, s2):
        """Calculate string similarity (simplified)"""
        # Simplified version for common cases
        if abs(len(s1) - len(s2)) > 2:
            return 0
        
        common_chars = sum(1 for c1, c2 in zip(s1, s2) if c1 == c2)
        return common_chars / max(len(s1), len(s2))
    
    def sort_products(self, sort_by='name', ascending=True):
        """Sort products using different algorithms"""
        products_list = list(self.products.values())
        
        # Add computed fields for sorting
        for product in products_list:
            product_id = product['product_id']
            product['total_stock'] = self.get_total_stock(product_id)
            product['earliest_expiry'] = self.get_earliest_expiry(product_id)
            product['days_left'] = self.get_days_left(product_id)
        
        # DSA: Sorting algorithm selection
        if sort_by == 'name':
            # Merge sort for name (stable sort)
            products_list = self.merge_sort(products_list, key=lambda x: x['name'].lower())
        elif sort_by == 'price':
            # Quick sort for price
            products_list = self.quick_sort(products_list, key=lambda x: x['price'])
        elif sort_by == 'expiry':
            # Insertion sort (good for nearly sorted expiry dates)
            products_list = self.insertion_sort(products_list, key=lambda x: x['earliest_expiry'] or '9999-12-31')
        elif sort_by == 'stock':
            # Bubble sort (simple for small lists)
            products_list = self.bubble_sort(products_list, key=lambda x: x['total_stock'])
        elif sort_by == 'days_left':
            # Selection sort
            products_list = self.selection_sort(products_list, key=lambda x: x['days_left'] or 9999)
        else:
            # Default: Python's Timsort
            products_list.sort(key=lambda x: x[sort_by])
        
        if not ascending:
            products_list.reverse()
        
        # Add batches to each product
        result = []
        for product in products_list:
            product_id = product['product_id']
            result.append({
                'product': product,
                'batches': self.batches.get(product_id, []),
                'total_stock': product['total_stock']
            })
        
        return result
    
    # DSA: Sorting Algorithms Implementation
    
    def merge_sort(self, arr, key=lambda x: x):
        """Merge Sort - O(n log n) stable sort"""
        if len(arr) <= 1:
            return arr
        
        mid = len(arr) // 2
        left = self.merge_sort(arr[:mid], key)
        right = self.merge_sort(arr[mid:], key)
        
        return self._merge(left, right, key)
    
    def _merge(self, left, right, key):
        result = []
        i = j = 0
        
        while i < len(left) and j < len(right):
            if key(left[i]) <= key(right[j]):
                result.append(left[i])
                i += 1
            else:
                result.append(right[j])
                j += 1
        
        result.extend(left[i:])
        result.extend(right[j:])
        return result
    
    def quick_sort(self, arr, key=lambda x: x):
        """Quick Sort - O(n log n) average case"""
        if len(arr) <= 1:
            return arr
        
        pivot = arr[len(arr) // 2]
        left = [x for x in arr if key(x) < key(pivot)]
        middle = [x for x in arr if key(x) == key(pivot)]
        right = [x for x in arr if key(x) > key(pivot)]
        
        return self.quick_sort(left, key) + middle + self.quick_sort(right, key)
    
    def insertion_sort(self, arr, key=lambda x: x):
        """Insertion Sort - O(n²) but good for small/nearly sorted lists"""
        for i in range(1, len(arr)):
            current = arr[i]
            j = i - 1
            
            while j >= 0 and key(arr[j]) > key(current):
                arr[j + 1] = arr[j]
                j -= 1
            
            arr[j + 1] = current
        
        return arr
    
    def bubble_sort(self, arr, key=lambda x: x):
        """Bubble Sort - O(n²) simple implementation"""
        n = len(arr)
        for i in range(n):
            for j in range(0, n - i - 1):
                if key(arr[j]) > key(arr[j + 1]):
                    arr[j], arr[j + 1] = arr[j + 1], arr[j]
        return arr
    
    def selection_sort(self, arr, key=lambda x: x):
        """Selection Sort - O(n²)"""
        for i in range(len(arr)):
            min_idx = i
            for j in range(i + 1, len(arr)):
                if key(arr[j]) < key(arr[min_idx]):
                    min_idx = j
            arr[i], arr[min_idx] = arr[min_idx], arr[i]
        return arr
    
    def get_expiring_soon(self, days_threshold=7):
        """Get products expiring soon using heap (DSA: Priority Queue)"""
        expiring = []
        today = datetime.now().date()
        
        for expiry_date, product_id, batch_id in self.expiry_heap:
            expiry = datetime.strptime(expiry_date, "%Y-%m-%d").date()
            days_left = (expiry - today).days
            
            if days_left <= days_threshold:
                if product_id in self.products:
                    product = self.products[product_id]
                    
                    # Find the specific batch
                    batch = None
                    if product_id in self.batches:
                        for b in self.batches[product_id]:
                            if b['batch_id'] == batch_id:
                                batch = b
                                break
                    
                    expiring.append({
                        'product': product,
                        'batch': batch,
                        'days_left': days_left,
                        'expiry_date': expiry_date
                    })
        
        return expiring
    
    def update_expiry_heap(self, product_id, expiry_date):
        """Update expiry heap when batches change"""
        # Remove old entries for this product
        self.expiry_heap = [item for item in self.expiry_heap if item[1] != product_id]
        
        # Add new entries for all batches
        if product_id in self.batches:
            for batch in self.batches[product_id]:
                heapq.heappush(self.expiry_heap, (batch['expiry_date'], product_id, batch['batch_id']))
        
        heapq.heapify(self.expiry_heap)
    
    def get_total_stock(self, product_id):
        """Calculate total stock across all batches"""
        if product_id not in self.batches:
            return 0
        return sum(batch['quantity'] for batch in self.batches[product_id])
    
    def get_earliest_expiry(self, product_id):
        """Get earliest expiry date among batches"""
        if product_id not in self.batches or not self.batches[product_id]:
            return None
        
        return min(batch['expiry_date'] for batch in self.batches[product_id])
    
    def get_days_left(self, product_id):
        """Calculate days until earliest expiry"""
        earliest = self.get_earliest_expiry(product_id)
        if not earliest:
            return None
        
        today = datetime.now().date()
        expiry = datetime.strptime(earliest, "%Y-%m-%d").date()
        return (expiry - today).days
    
    def build_search_index(self):
        """Build search index for faster searching"""
        self.search_index = {}
        for product_id, product in self.products.items():
            self.update_search_index(product_id, product['name'], product['location'])
    
    def update_search_index(self, product_id, name, location):
        """Update search index for a product"""
        # Index by words in name
        for word in name.lower().split():
            if word not in self.search_index:
                self.search_index[word] = set()
            self.search_index[word].add(product_id)
        
        # Index by location
        if location:
            for word in location.lower().split():
                if word not in self.search_index:
                    self.search_index[word] = set()
                self.search_index[word].add(product_id)
    
    def remove_from_search_index(self, product_id):
        """Remove product from search index"""
        words_to_remove = []
        for word, products in self.search_index.items():
            if product_id in products:
                products.remove(product_id)
                if not products:
                    words_to_remove.append(word)
        
        for word in words_to_remove:
            del self.search_index[word]
    
    def get_inventory_summary(self):
        """Get inventory statistics"""
        total_products = len(self.products)
        total_items = sum(self.get_total_stock(pid) for pid in self.products)
        
        total_value = 0
        for product_id, product in self.products.items():
            total_value += product['price'] * self.get_total_stock(product_id)
        
        expiring_soon = len(self.get_expiring_soon(7))
        
        low_stock_items = 0
        for product_id in self.products:
            if self.get_total_stock(product_id) < 10:
                low_stock_items += 1
        
        total_batches = sum(len(batches) for batches in self.batches.values())
        
        return {
            'total_products': total_products,
            'total_items': total_items,
            'total_value': round(total_value, 2),
            'expiring_soon': expiring_soon,
            'low_stock_items': low_stock_items,
            'total_batches': total_batches
        }