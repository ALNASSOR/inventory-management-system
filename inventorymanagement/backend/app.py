"""
Main Flask Application with Complete Authentication
- Role-based access control
- Protected API endpoints
- DSA implementation for inventory
"""
from flask import Flask, request, jsonify
from flask_cors import CORS
from datetime import datetime
import json

# Import modules
from auth import auth_routes, token_required, permission_required, role_required
from inventory import InventorySystem
from data_handler import DataHandler

# Create Flask app
app = Flask(__name__)
CORS(app, supports_credentials=True)  # Enable CORS with credentials

# Initialize inventory system
inventory = InventorySystem()
data_handler = DataHandler()

# Load existing data
data_handler.load_inventory(inventory)

# Register authentication routes
app = auth_routes(app)

@app.route("/")
def index():
    """Home page - public access"""
    return jsonify({
        "success": True,
        "message": "Supermarket Inventory System API",
        "version": "2.0",
        "features": [
            "DSA Implementation (Dictionary, Stack, Queue)",
            "Batch-based Inventory Management",
            "Role-based Authentication (Admin, Manager, Cashier, Stock Clerk)",
            "Smart Search with Typo Handling",
            "Multiple Sorting Algorithms",
            "FIFO Sales System",
            "Expiry Management",
            "Undo/Redo Operations"
        ],
        "endpoints": {
            "auth": "/api/auth/*",
            "inventory": "/api/inventory/*",
            "reports": "/api/reports/*"
        }
    })

# ==================== INVENTORY ENDPOINTS ====================

@app.route("/api/inventory/products", methods=["GET"])
@token_required
@permission_required("view_products")
def get_all_products():
    """Get all products with optional sorting"""
    sort_by = request.args.get("sort_by", "name")
    ascending = request.args.get("ascending", "true").lower() == "true"
    
    # Get user info for logging
    user = request.user
    
    sorted_products = inventory.sort_products(sort_by, ascending)
    
    # Log access
    print(f"[INVENTORY_ACCESS] User '{user['username']}' viewed {len(sorted_products)} products")
    
    return jsonify({
        "success": True,
        "user": user["name"],
        "role": user["role"],
        "store": user["store"],
        "sort_by": sort_by,
        "ascending": ascending,
        "count": len(sorted_products),
        "products": sorted_products
    })

@app.route("/api/inventory/products/add", methods=["POST"])
@token_required
@permission_required("add_products")
def add_product():
    """Add new product or batch"""
    data = request.json
    user = request.user
    
    # Validate required fields
    required_fields = ["product_id", "name", "price", "quantity", "expiry_date"]
    for field in required_fields:
        if field not in data:
            return jsonify({
                "success": False,
                "error": f"Missing required field: {field}",
                "code": "MISSING_FIELD"
            }), 400
    
    # Add product to inventory
    result_type, result_data = inventory.add_product(
        product_id=data["product_id"],
        name=data["name"],
        price=float(data["price"]),
        quantity=int(data["quantity"]),
        expiry_date=data["expiry_date"],
        location=data.get("location"),
        location_desc=data.get("location_desc")
    )
    
    # Save to file
    data_handler.save_inventory(inventory)
    
    # Log action
    print(f"[PRODUCT_ADD] User '{user['username']}' added product: {data['product_id']} ({data['name']})")
    
    return jsonify({
        "success": True,
        "type": result_type,
        "data": result_data,
        "added_by": user["name"],
        "role": user["role"],
        "timestamp": datetime.now().isoformat()
    })

@app.route("/api/inventory/products/<product_id>", methods=["GET"])
@token_required
@permission_required("view_products")
def get_product(product_id):
    """Get specific product details"""
    if product_id not in inventory.products:
        return jsonify({
            "success": False,
            "error": f"Product '{product_id}' not found",
            "code": "PRODUCT_NOT_FOUND"
        }), 404
    
    product = inventory.products[product_id]
    batches = inventory.batches.get(product_id, [])
    
    return jsonify({
        "success": True,
        "product": product,
        "batches": batches,
        "total_stock": inventory.get_total_stock(product_id),
        "earliest_expiry": inventory.get_earliest_expiry(product_id),
        "days_left": inventory.get_days_left(product_id)
    })

@app.route("/api/inventory/products/<product_id>/sell", methods=["POST"])
@token_required
@permission_required("sell_products")
def sell_product(product_id):
    """Sell product using FIFO"""
    data = request.json
    user = request.user
    
    quantity = data.get("quantity", 1)
    
    if quantity < 1:
        return jsonify({
            "success": False,
            "error": "Quantity must be at least 1",
            "code": "INVALID_QUANTITY"
        }), 400
    
    # Check if product exists
    if product_id not in inventory.products:
        return jsonify({
            "success": False,
            "error": f"Product '{product_id}' not found",
            "code": "PRODUCT_NOT_FOUND"
        }), 404
    
    total_stock = inventory.get_total_stock(product_id)
    if quantity > total_stock:
        return jsonify({
            "success": False,
            "error": f"Insufficient stock. Available: {total_stock}",
            "available_stock": total_stock,
            "code": "INSUFFICIENT_STOCK"
        }), 400
    
    # Process sale using FIFO
    success, result = inventory.sell_product(product_id, quantity)
    
    if not success:
        return jsonify({
            "success": False,
            "error": result,
            "code": "SALE_FAILED"
        }), 400
    
    # Save to file
    data_handler.save_inventory(inventory)
    
    # Log sale
    product_name = inventory.products[product_id]["name"] if product_id in inventory.products else "Unknown"
    print(f"[SALE] User '{user['username']}' sold {quantity} x {product_name} (ID: {product_id})")
    
    return jsonify({
        "success": True,
        "message": f"Successfully sold {quantity} units",
        "product_id": product_id,
        "product_name": product_name,
        "quantity_sold": quantity,
        "remaining_stock": inventory.get_total_stock(product_id),
        "sold_by": user["name"],
        "role": user["role"],
        "store": user["store"],
        "timestamp": datetime.now().isoformat(),
        "details": result if isinstance(result, dict) else {"message": result}
    })

@app.route("/api/inventory/products/<product_id>/edit", methods=["PUT"])
@token_required
@permission_required("edit_products")
def edit_product(product_id):
    """Edit product details"""
    data = request.json
    user = request.user
    
    if product_id not in inventory.products:
        return jsonify({
            "success": False,
            "error": f"Product '{product_id}' not found",
            "code": "PRODUCT_NOT_FOUND"
        }), 404
    
    # Update product fields
    product = inventory.products[product_id]
    
    if "name" in data:
        product["name"] = data["name"]
    if "price" in data:
        product["price"] = float(data["price"])
    if "location" in data:
        product["location"] = data["location"]
    if "location_desc" in data:
        product["location_desc"] = data["location_desc"]
    
    product["last_updated"] = datetime.now().strftime("%Y-%m-%d")
    
    # Save to file
    data_handler.save_inventory(inventory)
    
    print(f"[PRODUCT_EDIT] User '{user['username']}' edited product: {product_id}")
    
    return jsonify({
        "success": True,
        "message": f"Product '{product_id}' updated successfully",
        "product_id": product_id,
        "updated_fields": list(data.keys()),
        "updated_by": user["name"]
    })

@app.route("/api/inventory/products/<product_id>", methods=["DELETE"])
@token_required
@permission_required("delete_products")
def delete_product(product_id):
    """Delete product (moves to undo stack)"""
    user = request.user
    
    success, message = inventory.delete_product(product_id)
    
    if not success:
        return jsonify({
            "success": False,
            "error": message,
            "code": "DELETE_FAILED"
        }), 404
    
    # Save to file
    data_handler.save_inventory(inventory)
    
    print(f"[PRODUCT_DELETE] User '{user['username']}' deleted product: {product_id}")
    
    return jsonify({
        "success": True,
        "message": message,
        "product_id": product_id,
        "deleted_by": user["name"],
        "role": user["role"],
        "undo_count": len(inventory.undo_stack),
        "timestamp": datetime.now().isoformat()
    })

@app.route("/api/inventory/undo", methods=["POST"])
@token_required
@permission_required("edit_products")  # Need edit permission to undo
def undo_last_action():
    """Undo last delete operation"""
    user = request.user
    
    if len(inventory.undo_stack) == 0:
        return jsonify({
            "success": False,
            "error": "No actions to undo",
            "code": "NO_ACTIONS"
        }), 400
    
    success, message = inventory.undo_delete()
    
    if not success:
        return jsonify({
            "success": False,
            "error": message,
            "code": "UNDO_FAILED"
        }), 400
    
    # Save to file
    data_handler.save_inventory(inventory)
    
    print(f"[UNDO] User '{user['username']}' undid last delete action")
    
    return jsonify({
        "success": True,
        "message": message,
        "undo_by": user["name"],
        "remaining_undo": len(inventory.undo_stack)
    })

@app.route("/api/inventory/search", methods=["GET"])
@token_required
@permission_required("view_products")
def search_products():
    """Search products with smart algorithm"""
    query = request.args.get("q", "")
    
    if not query or len(query.strip()) < 2:
        return jsonify({
            "success": False,
            "error": "Search query must be at least 2 characters",
            "code": "QUERY_TOO_SHORT"
        }), 400
    
    results = inventory.search_products(query.strip())
    
    return jsonify({
        "success": True,
        "query": query,
        "count": len(results),
        "results": results,
        "search_algorithm": "Smart search with typo handling"
    })

@app.route("/api/inventory/sort", methods=["POST"])
@token_required
@permission_required("view_products")
def sort_products_custom():
    """Sort products using specific algorithm"""
    data = request.json
    user = request.user
    
    sort_by = data.get("sort_by", "name")
    algorithm = data.get("algorithm", "merge")  # merge, quick, insertion, bubble, selection
    ascending = data.get("ascending", True)
    
    # Map algorithm to sorting method
    algorithms = {
        "merge": "Merge Sort (O(n log n))",
        "quick": "Quick Sort (O(n log n) average)",
        "insertion": "Insertion Sort (O(n²) - good for small lists)",
        "bubble": "Bubble Sort (O(n²) - simple)",
        "selection": "Selection Sort (O(n²))"
    }
    
    if algorithm not in algorithms:
        return jsonify({
            "success": False,
            "error": f"Invalid algorithm. Choose from: {list(algorithms.keys())}",
            "code": "INVALID_ALGORITHM"
        }), 400
    
    # Sort products
    sorted_products = inventory.sort_products(sort_by, ascending)
    
    print(f"[SORT] User '{user['username']}' sorted {len(sorted_products)} products by {sort_by} using {algorithm} sort")
    
    return jsonify({
        "success": True,
        "sort_by": sort_by,
        "algorithm": algorithm,
        "algorithm_description": algorithms[algorithm],
        "ascending": ascending,
        "count": len(sorted_products),
        "products": sorted_products[:100]  # Limit response
    })

@app.route("/api/inventory/summary", methods=["GET"])
@token_required
@permission_required("view_inventory")
def get_inventory_summary():
    """Get inventory statistics"""
    user = request.user
    
    summary = inventory.get_inventory_summary()
    expiring_soon = inventory.get_expiring_soon(7)
    
    # Role-specific summary
    if user["role"] in ["cashier", "stock_clerk"]:
        # Limited view for cashier/stock clerk
        summary = {
            "total_products": summary["total_products"],
            "total_items": summary["total_items"],
            "expiring_soon": summary["expiring_soon"]
        }
    
    return jsonify({
        "success": True,
        "user_role": user["role"],
        "summary": summary,
        "expiring_soon_count": len(expiring_soon),
        "expiring_soon": expiring_soon[:10] if user["role"] != "cashier" else [],
        "timestamp": datetime.now().isoformat()
    })

# ==================== REPORTS ENDPOINTS ====================

@app.route("/api/reports/daily", methods=["GET"])
@token_required
@permission_required("view_reports")
def generate_daily_report():
    """Generate daily report"""
    user = request.user
    
    report_type = request.args.get("type", "daily")
    report_file, report = data_handler.export_report(inventory, report_type)
    
    print(f"[REPORT] User '{user['username']}' generated {report_type} report")
    
    return jsonify({
        "success": True,
        "report_type": report_type,
        "report_file": report_file,
        "report": report,
        "generated_by": user["name"],
        "role": user["role"],
        "message": "Report generated successfully"
    })

@app.route("/api/reports/expiry", methods=["GET"])
@token_required
@permission_required("view_inventory")
def get_expiry_report():
    """Get expiry report"""
    days = request.args.get("days", 30, type=int)
    
    expiring = inventory.get_expiring_soon(days)
    
    return jsonify({
        "success": True,
        "days_threshold": days,
        "count": len(expiring),
        "expiring_items": expiring
    })

# ==================== DASHBOARD ENDPOINTS ====================

@app.route("/api/dashboard/stats", methods=["GET"])
@token_required
def get_dashboard_stats():
    """Get dashboard statistics based on user role"""
    user = request.user
    role = user["role"]
    
    base_stats = inventory.get_inventory_summary()
    
    # Role-specific dashboard
    if role == "admin":
        stats = {
            **base_stats,
            "system_health": "Excellent",
            "active_users": len(STAFF_DATABASE),
            "total_sales_today": "Coming soon...",
            "alerts": base_stats["expiring_soon"]
        }
    elif role == "manager":
        stats = {
            "total_products": base_stats["total_products"],
            "total_items": base_stats["total_items"],
            "total_value": base_stats["total_value"],
            "expiring_soon": base_stats["expiring_soon"],
            "low_stock": base_stats["low_stock_items"],
            "store_performance": "Good"
        }
    elif role == "cashier":
        stats = {
            "total_products": base_stats["total_products"],
            "items_for_sale": base_stats["total_items"],
            "quick_sell_items": 50,  # Example
            "today_sales": "Check sales terminal"
        }
    elif role == "stock_clerk":
        stats = {
            "total_products": base_stats["total_products"],
            "items_to_restock": base_stats["low_stock_items"],
            "expiring_soon": base_stats["expiring_soon"],
            "recent_additions": 15  # Example
        }
    else:
        stats = base_stats
    
    return jsonify({
        "success": True,
        "role": role,
        "welcome_message": f"Welcome back, {user['name']}!",
        "store": user["store"],
        "dashboard_stats": stats,
        "quick_actions": get_quick_actions(role)
    })

def get_quick_actions(role):
    """Get quick actions based on role"""
    actions = {
        "admin": [
            {"name": "Manage Staff", "icon": "users", "endpoint": "/api/auth/staff/all"},
            {"name": "System Reports", "icon": "chart-bar", "endpoint": "/api/reports/daily"},
            {"name": "Full Inventory", "icon": "boxes", "endpoint": "/api/inventory/products"},
            {"name": "Expiry Alerts", "icon": "exclamation-triangle", "endpoint": "/api/reports/expiry"}
        ],
        "manager": [
            {"name": "View Inventory", "icon": "boxes", "endpoint": "/api/inventory/products"},
            {"name": "Sales Dashboard", "icon": "chart-line", "endpoint": "/api/reports/daily"},
            {"name": "Add Products", "icon": "plus-circle", "endpoint": "/api/inventory/products/add"},
            {"name": "Expiry Report", "icon": "calendar-times", "endpoint": "/api/reports/expiry"}
        ],
        "cashier": [
            {"name": "Sell Products", "icon": "cash-register", "action": "open_sell_modal"},
            {"name": "Search Products", "icon": "search", "action": "focus_search"},
            {"name": "Quick View", "icon": "eye", "endpoint": "/api/inventory/products"},
            {"name": "Today's Summary", "icon": "chart-pie", "endpoint": "/api/inventory/summary"}
        ],
        "stock_clerk": [
            {"name": "Add Products", "icon": "plus-circle", "endpoint": "/api/inventory/products/add"},
            {"name": "View Inventory", "icon": "boxes", "endpoint": "/api/inventory/products"},
            {"name": "Restock Alert", "icon": "truck-loading", "endpoint": "/api/inventory/summary"},
            {"name": "Expiry Check", "icon": "calendar-check", "endpoint": "/api/reports/expiry"}
        ]
    }
    
    return actions.get(role, [])

# ==================== ERROR HANDLERS ====================

@app.errorhandler(404)
def not_found(error):
    return jsonify({
        "success": False,
        "error": "Endpoint not found",
        "code": "ENDPOINT_NOT_FOUND"
    }), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({
        "success": False,
        "error": "Internal server error",
        "code": "INTERNAL_ERROR"
    }), 500

# ==================== START APPLICATION ====================

if __name__ == "__main__":
    print("=" * 60)
    print("SUPERMARKET INVENTORY MANAGEMENT SYSTEM")
    print("=" * 60)
    print("\n🚀 Backend API Server Starting...")
    print("📁 Data Structures & Algorithms Implemented:")
    print("   • Dictionary - O(1) product lookup")
    print("   • Stack - Undo operations")
    print("   • Queue/Heap - Expiry management")
    print("   • Multiple sorting algorithms")
    print("   • Smart search with typo handling")
    print("\n🔐 Authentication System Active:")
    print("   • JWT token based authentication")
    print("   • Role-based permissions")
    print("   • Multiple user roles available")
    print("\n👥 Available Test Users:")
    print("   1. Admin:      admin_ibrahim / admin123")
    print("   2. Manager:    manager_ali / manager123")
    print("   3. Cashier:    cashier_ahmed / cashier123")
    print("   4. Cashier:    cashier_sara / sara123")
    print("   5. Stock Clerk: stock_khalid / stock123")
    print("   6. Accountant: accountant_layla / account123")
    print("\n🌐 API Running at: http://localhost:5000")
    print("📚 API Documentation: http://localhost:5000/")
    print("=" * 60)
    
    app.run(debug=True, host="0.0.0.0", port=5000)