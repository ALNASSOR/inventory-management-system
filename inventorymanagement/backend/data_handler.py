"""
File operations and data persistence for Supermarket Inventory System
- JSON file storage
- Data backup and restoration
- Report generation
"""
import json
import os
from datetime import datetime
import shutil

class DataHandler:
    """Handles all file operations for the inventory system"""
    
    def __init__(self, data_dir='data'):
        """
        Initialize data handler
        Args:
            data_dir: Directory to store data files
        """
        self.data_dir = data_dir
        self.inventory_file = os.path.join(data_dir, 'inventory.json')
        self.backup_dir = os.path.join(data_dir, 'backups')
        
        # Create directories if they don't exist
        self.create_directories()
    
    def create_directories(self):
        """Create necessary directories"""
        os.makedirs(self.data_dir, exist_ok=True)
        os.makedirs(self.backup_dir, exist_ok=True)
    
    def save_inventory(self, inventory_system):
        """
        Save complete inventory data to JSON file
        Args:
            inventory_system: InventorySystem object
        Returns:
            bool: True if saved successfully
        """
        try:
            # Create data dictionary
            data = {
                'metadata': {
                    'saved_at': datetime.now().isoformat(),
                    'total_products': len(inventory_system.products),
                    'total_items': sum(inventory_system.get_total_stock(pid) 
                                     for pid in inventory_system.products),
                    'version': '2.0'
                },
                'products': inventory_system.products,
                'batches': inventory_system.batches,
                'undo_stack': inventory_system.undo_stack,
                'expiry_heap': list(inventory_system.expiry_heap)
            }
            
            # Save to file
            with open(self.inventory_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
            # Create backup
            self.create_backup()
            
            print(f"[DATA] Inventory saved successfully: {len(inventory_system.products)} products")
            return True
            
        except Exception as e:
            print(f"[ERROR] Failed to save inventory: {e}")
            return False
    
    def load_inventory(self, inventory_system):
        """
        Load inventory data from JSON file
        Args:
            inventory_system: InventorySystem object to load data into
        Returns:
            bool: True if loaded successfully
        """
        if not os.path.exists(self.inventory_file):
            print(f"[DATA] No inventory file found at {self.inventory_file}")
            return False
        
        try:
            with open(self.inventory_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Load products
            inventory_system.products = data.get('products', {})
            
            # Load batches
            inventory_system.batches = data.get('batches', {})
            
            # Load undo stack
            inventory_system.undo_stack = data.get('undo_stack', [])
            
            # Load expiry heap (convert list of lists to list of tuples)
            expiry_heap_data = data.get('expiry_heap', [])
            inventory_system.expiry_heap = []
            for item in expiry_heap_data:
                if isinstance(item, list) and len(item) >= 3:
                    inventory_system.expiry_heap.append((item[0], item[1], item[2]))
            
            # Rebuild search index
            inventory_system.build_search_index()
            
            metadata = data.get('metadata', {})
            print(f"[DATA] Inventory loaded: {len(inventory_system.products)} products, "
                  f"{sum(len(b) for b in inventory_system.batches.values())} batches")
            
            return True
            
        except json.JSONDecodeError as e:
            print(f"[ERROR] Invalid JSON in inventory file: {e}")
            # Try to restore from backup
            return self.restore_from_backup(inventory_system)
        except Exception as e:
            print(f"[ERROR] Failed to load inventory: {e}")
            return False
    
    def create_backup(self):
        """Create backup of inventory file"""
        try:
            if not os.path.exists(self.inventory_file):
                return False
            
            # Create backup filename with timestamp
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_file = os.path.join(self.backup_dir, f'inventory_backup_{timestamp}.json')
            
            # Copy file
            shutil.copy2(self.inventory_file, backup_file)
            
            # Keep only last 5 backups
            self.cleanup_old_backups()
            
            print(f"[BACKUP] Created backup: {backup_file}")
            return True
            
        except Exception as e:
            print(f"[ERROR] Backup failed: {e}")
            return False
    
    def cleanup_old_backups(self, keep_last=5):
        """Keep only specified number of recent backups"""
        try:
            backup_files = []
            for file in os.listdir(self.backup_dir):
                if file.startswith('inventory_backup_') and file.endswith('.json'):
                    file_path = os.path.join(self.backup_dir, file)
                    backup_files.append((file_path, os.path.getmtime(file_path)))
            
            # Sort by modification time (oldest first)
            backup_files.sort(key=lambda x: x[1])
            
            # Remove old backups
            for i in range(len(backup_files) - keep_last):
                os.remove(backup_files[i][0])
                
        except Exception as e:
            print(f"[ERROR] Backup cleanup failed: {e}")
    
    def restore_from_backup(self, inventory_system, backup_file=None):
        """
        Restore inventory from backup file
        Args:
            inventory_system: InventorySystem object
            backup_file: Specific backup file to restore (optional)
        Returns:
            bool: True if restored successfully
        """
        try:
            if backup_file:
                # Restore from specific backup
                if not os.path.exists(backup_file):
                    print(f"[ERROR] Backup file not found: {backup_file}")
                    return False
                restore_file = backup_file
            else:
                # Find latest backup
                backup_files = []
                for file in os.listdir(self.backup_dir):
                    if file.startswith('inventory_backup_') and file.endswith('.json'):
                        file_path = os.path.join(self.backup_dir, file)
                        backup_files.append((file_path, os.path.getmtime(file_path)))
                
                if not backup_files:
                    print("[ERROR] No backup files found")
                    return False
                
                # Get most recent backup
                backup_files.sort(key=lambda x: x[1], reverse=True)
                restore_file = backup_files[0][0]
            
            # Restore from backup
            print(f"[RESTORE] Restoring from backup: {restore_file}")
            shutil.copy2(restore_file, self.inventory_file)
            
            # Load the restored data
            return self.load_inventory(inventory_system)
            
        except Exception as e:
            print(f"[ERROR] Restore failed: {e}")
            return False
    
    def export_report(self, inventory_system, report_type='daily'):
        """
        Export various types of reports
        Args:
            inventory_system: InventorySystem object
            report_type: 'daily', 'expiry', 'inventory', 'sales'
        Returns:
            tuple: (report_file_path, report_data)
        """
        try:
            if report_type == 'daily':
                report_data = self.generate_daily_report(inventory_system)
            elif report_type == 'expiry':
                report_data = self.generate_expiry_report(inventory_system)
            elif report_type == 'inventory':
                report_data = self.generate_inventory_report(inventory_system)
            elif report_type == 'sales':
                report_data = self.generate_sales_report(inventory_system)
            else:
                report_data = {"error": "Invalid report type"}
            
            # Generate filename
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            report_filename = f"report_{report_type}_{timestamp}.json"
            report_file = os.path.join(self.data_dir, report_filename)
            
            # Save report to file
            with open(report_file, 'w', encoding='utf-8') as f:
                json.dump(report_data, f, indent=2, ensure_ascii=False)
            
            print(f"[REPORT] Generated {report_type} report: {report_file}")
            return report_file, report_data
            
        except Exception as e:
            print(f"[ERROR] Report generation failed: {e}")
            error_report = {"error": str(e), "report_type": report_type}
            return None, error_report
    
    def generate_daily_report(self, inventory_system):
        """Generate daily sales and inventory report"""
        summary = inventory_system.get_inventory_summary()
        expiring_soon = inventory_system.get_expiring_soon(7)
        
        report = {
            'report_type': 'daily',
            'date': datetime.now().strftime('%Y-%m-%d'),
            'generated_at': datetime.now().isoformat(),
            'summary': summary,
            'expiring_soon': {
                'count': len(expiring_soon),
                'items': expiring_soon[:20]  # Limit to 20 items
            },
            'low_stock_items': self.get_low_stock_items(inventory_system),
            'top_products': self.get_top_products_by_value(inventory_system, limit=10),
            'recommendations': self.generate_recommendations(inventory_system)
        }
        
        return report
    
    def generate_expiry_report(self, inventory_system, days_threshold=30):
        """Generate expiry report"""
        expiring_items = inventory_system.get_expiring_soon(days_threshold)
        
        # Categorize by days left
        categories = {
            'expired': [],
            'this_week': [],
            'next_week': [],
            'this_month': []
        }
        
        for item in expiring_items:
            days_left = item.get('days_left', 999)
            
            if days_left < 0:
                categories['expired'].append(item)
            elif days_left <= 7:
                categories['this_week'].append(item)
            elif days_left <= 14:
                categories['next_week'].append(item)
            elif days_left <= 30:
                categories['this_month'].append(item)
        
        report = {
            'report_type': 'expiry',
            'generated_at': datetime.now().isoformat(),
            'days_threshold': days_threshold,
            'total_items_expiring': len(expiring_items),
            'categories': categories,
            'urgent_action_needed': len(categories['expired']) + len(categories['this_week']) > 0,
            'suggested_actions': self.generate_expiry_actions(categories)
        }
        
        return report
    
    def generate_inventory_report(self, inventory_system):
        """Generate complete inventory report"""
        products_list = []
        total_value = 0
        
        for product_id, product in inventory_system.products.items():
            batches = inventory_system.batches.get(product_id, [])
            total_stock = inventory_system.get_total_stock(product_id)
            product_value = product.get('price', 0) * total_stock
            total_value += product_value
            
            product_info = {
                'product_id': product_id,
                'name': product.get('name'),
                'price': product.get('price'),
                'location': product.get('location'),
                'location_desc': product.get('location_desc'),
                'total_stock': total_stock,
                'total_value': round(product_value, 2),
                'batches_count': len(batches),
                'batches': batches,
                'earliest_expiry': inventory_system.get_earliest_expiry(product_id),
                'days_left': inventory_system.get_days_left(product_id)
            }
            products_list.append(product_info)
        
        # Sort by value (highest first)
        products_list.sort(key=lambda x: x['total_value'], reverse=True)
        
        summary = inventory_system.get_inventory_summary()
        
        report = {
            'report_type': 'inventory',
            'generated_at': datetime.now().isoformat(),
            'summary': {
                **summary,
                'average_product_value': round(total_value / len(products_list), 2) if products_list else 0,
                'highest_value_product': products_list[0] if products_list else None,
                'lowest_stock_product': min(products_list, key=lambda x: x['total_stock']) if products_list else None
            },
            'total_products': len(products_list),
            'products': products_list[:100],  # Limit to 100 products in report
            'by_category': self.categorize_products(products_list),
            'export_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        
        return report
    
    def generate_sales_report(self, inventory_system):
        """Generate sales report (placeholder for sales data)"""
        # Note: For now, this is a placeholder
        # In a real system, you would track sales transactions
        
        report = {
            'report_type': 'sales',
            'generated_at': datetime.now().isoformat(),
            'message': 'Sales tracking will be implemented in future version',
            'suggested_features': [
                'Track daily sales transactions',
                'Calculate revenue per product',
                'Identify best-selling items',
                'Generate sales trends',
                'Predict future sales'
            ]
        }
        
        return report
    
    def get_low_stock_items(self, inventory_system, threshold=10):
        """Get items with low stock"""
        low_stock = []
        
        for product_id, product in inventory_system.products.items():
            total_stock = inventory_system.get_total_stock(product_id)
            if total_stock < threshold:
                low_stock.append({
                    'product_id': product_id,
                    'name': product.get('name'),
                    'current_stock': total_stock,
                    'threshold': threshold,
                    'location': product.get('location'),
                    'need_restock': total_stock < 5
                })
        
        # Sort by stock level (lowest first)
        low_stock.sort(key=lambda x: x['current_stock'])
        
        return low_stock[:20]  # Return top 20
    
    def get_top_products_by_value(self, inventory_system, limit=10):
        """Get top products by total value"""
        product_values = []
        
        for product_id, product in inventory_system.products.items():
            total_stock = inventory_system.get_total_stock(product_id)
            total_value = product.get('price', 0) * total_stock
            
            if total_value > 0:
                product_values.append({
                    'product_id': product_id,
                    'name': product.get('name'),
                    'total_value': round(total_value, 2),
                    'stock': total_stock,
                    'price': product.get('price')
                })
        
        # Sort by value (highest first)
        product_values.sort(key=lambda x: x['total_value'], reverse=True)
        
        return product_values[:limit]
    
    def categorize_products(self, products_list):
        """Categorize products for reporting"""
        categories = {
            'high_value': [],    # Value > $1000
            'medium_value': [],  # Value $100-$1000
            'low_value': [],     # Value < $100
            'expiring_soon': [], # Expiring in < 7 days
            'out_of_stock': [],  # Stock = 0
            'need_restock': []   # Stock < 5
        }
        
        for product in products_list:
            value = product.get('total_value', 0)
            stock = product.get('total_stock', 0)
            days_left = product.get('days_left', 999)
            
            if value > 1000:
                categories['high_value'].append(product)
            elif value > 100:
                categories['medium_value'].append(product)
            else:
                categories['low_value'].append(product)
            
            if days_left is not None and days_left < 7:
                categories['expiring_soon'].append(product)
            
            if stock == 0:
                categories['out_of_stock'].append(product)
            elif stock < 5:
                categories['need_restock'].append(product)
        
        return categories
    
    def generate_recommendations(self, inventory_system):
        """Generate business recommendations based on inventory"""
        recommendations = []
        summary = inventory_system.get_inventory_summary()
        expiring_soon = inventory_system.get_expiring_soon(7)
        low_stock = self.get_low_stock_items(inventory_system, 5)
        
        # Check for expired items
        expired_count = len([item for item in expiring_soon if item.get('days_left', 0) < 0])
        if expired_count > 0:
            recommendations.append({
                'type': 'urgent',
                'message': f'⚠️ {expired_count} items have expired. Remove from shelves immediately.',
                'action': 'remove_expired'
            })
        
        # Check for items expiring this week
        expiring_week = len([item for item in expiring_soon if 0 <= item.get('days_left', 999) <= 7])
        if expiring_week > 0:
            recommendations.append({
                'type': 'warning',
                'message': f'📅 {expiring_week} items expire this week. Consider discounts or promotions.',
                'action': 'apply_discounts'
            })
        
        # Check for low stock
        if len(low_stock) > 0:
            recommendations.append({
                'type': 'info',
                'message': f'📦 {len(low_stock)} items are low in stock. Time to reorder.',
                'action': 'reorder_stock',
                'items': [item['name'] for item in low_stock[:5]]
            })
        
        # Check inventory value
        total_value = summary.get('total_value', 0)
        if total_value > 10000:
            recommendations.append({
                'type': 'success',
                'message': f'💰 High inventory value: ${total_value:,.2f}. Good stock levels.',
                'action': 'maintain'
            })
        elif total_value < 1000:
            recommendations.append({
                'type': 'warning',
                'message': f'💰 Low inventory value: ${total_value:,.2f}. Consider increasing stock.',
                'action': 'increase_stock'
            })
        
        # Add general recommendation
        if not recommendations:
            recommendations.append({
                'type': 'success',
                'message': '✅ Inventory is in good condition. No urgent actions needed.',
                'action': 'continue_monitoring'
            })
        
        return recommendations
    
    def generate_expiry_actions(self, categories):
        """Generate actions for expiry report"""
        actions = []
        
        if categories['expired']:
            actions.append({
                'priority': 'critical',
                'action': 'REMOVE',
                'items_count': len(categories['expired']),
                'message': 'Remove expired items immediately',
                'details': 'These items should not be sold'
            })
        
        if categories['this_week']:
            actions.append({
                'priority': 'high',
                'action': 'DISCOUNT',
                'items_count': len(categories['this_week']),
                'message': 'Apply 50% discount',
                'details': 'Sell these items within 7 days'
            })
        
        if categories['next_week']:
            actions.append({
                'priority': 'medium',
                'action': 'PROMOTE',
                'items_count': len(categories['next_week']),
                'message': 'Feature in promotions',
                'details': 'Highlight these items in store'
            })
        
        if categories['this_month']:
            actions.append({
                'priority': 'low',
                'action': 'MONITOR',
                'items_count': len(categories['this_month']),
                'message': 'Monitor expiry dates',
                'details': 'Check again in 2 weeks'
            })
        
        return actions
    
    def export_to_csv(self, inventory_system, filename=None):
        """
        Export inventory to CSV format
        Args:
            inventory_system: InventorySystem object
            filename: Output filename (optional)
        Returns:
            str: Path to exported CSV file
        """
        try:
            if not filename:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f"inventory_export_{timestamp}.csv"
            
            csv_file = os.path.join(self.data_dir, filename)
            
            # Generate CSV content
            csv_lines = []
            csv_lines.append("Product ID,Name,Price,Stock,Location,Expiry Date,Days Left,Total Value")
            
            for product_id, product in inventory_system.products.items():
                total_stock = inventory_system.get_total_stock(product_id)
                earliest_expiry = inventory_system.get_earliest_expiry(product_id)
                days_left = inventory_system.get_days_left(product_id)
                total_value = product.get('price', 0) * total_stock
                
                csv_lines.append(
                    f'{product_id},'
                    f'"{product.get("name", "")}",'
                    f'{product.get("price", 0)},'
                    f'{total_stock},'
                    f'"{product.get("location", "")}",'
                    f'{earliest_expiry or "N/A"},'
                    f'{days_left or "N/A"},'
                    f'{total_value}'
                )
            
            # Write to file
            with open(csv_file, 'w', encoding='utf-8') as f:
                f.write('\n'.join(csv_lines))
            
            print(f"[EXPORT] Inventory exported to CSV: {csv_file}")
            return csv_file
            
        except Exception as e:
            print(f"[ERROR] CSV export failed: {e}")
            return None
    
    def get_system_info(self):
        """Get system information and statistics"""
        try:
            info = {
                'data_directory': self.data_dir,
                'inventory_file': self.inventory_file,
                'backup_directory': self.backup_dir,
                'inventory_file_exists': os.path.exists(self.inventory_file),
                'last_modified': None,
                'file_size': None,
                'backup_count': 0
            }
            
            # Get inventory file info
            if os.path.exists(self.inventory_file):
                stat = os.stat(self.inventory_file)
                info['last_modified'] = datetime.fromtimestamp(stat.st_mtime).isoformat()
                info['file_size'] = f"{stat.st_size / 1024:.2f} KB"
            
            # Count backup files
            if os.path.exists(self.backup_dir):
                backup_files = [f for f in os.listdir(self.backup_dir) 
                              if f.startswith('inventory_backup_') and f.endswith('.json')]
                info['backup_count'] = len(backup_files)
            
            return info
            
        except Exception as e:
            print(f"[ERROR] Failed to get system info: {e}")
            return {}

# For testing
if __name__ == "__main__":
    print("Data Handler Module")
    handler = DataHandler()
    print(f"Data directory: {handler.data_dir}")
    print(f"Inventory file: {handler.inventory_file}")
    print(f"Backup directory: {handler.backup_dir}")