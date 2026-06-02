"""
Complete Authentication System for Supermarket Staff
- JWT token based authentication
- Role-based permissions
- Multiple user types: Admin, Manager, Cashier, Stock Clerk
"""
import jwt
import datetime
from functools import wraps
from flask import request, jsonify

# Secret key for JWT tokens (in production, use environment variable)
SECRET_KEY = "supermarket-inventory-secret-2024-dsa-project"

# Staff Database with different roles and permissions
STAFF_DATABASE = {
    # Admin - Full system access
    "admin_ibrahim": {
        "password": "admin123",
        "name": "Ibrahim",
        "role": "admin",
        "store": "Main Branch",
        "department": "Administration",
        "permissions": [
            "view_all", "add_products", "edit_products", "delete_products",
            "sell_products", "view_reports", "manage_staff", "system_settings"
        ],
        "email": "mnembaorg@gmail.com",
        "phone": "+1234567890",
        "employee_id": "EMP001"
    },
    
    # Manager - Store management
    "manager_ali": {
        "password": "manager123",
        "name": "Ali",
        "role": "manager",
        "store": "Branch 2",
        "department": "Management",
        "permissions": [
            "view_all", "add_products", "edit_products", "sell_products",
            "view_reports", "manage_inventory", "view_staff"
        ],
        "email": "ali@supermarket.com",
        "phone": "+9876543210",
        "employee_id": "EMP002"
    },
    
    # Senior Cashier - Sales focus
    "cashier_ahmed": {
        "password": "cashier123",
        "name": "Ahmed",
        "role": "cashier",
        "store": "Main Branch",
        "department": "Sales",
        "permissions": ["view_products", "sell_products", "view_sales"],
        "email": "ahmed@supermarket.com",
        "phone": "+1122334455",
        "employee_id": "EMP003"
    },
    
    # Junior Cashier - Limited sales
    "cashier_sara": {
        "password": "sara123",
        "name": "Sara",
        "role": "cashier",
        "store": "Branch 2",
        "department": "Sales",
        "permissions": ["view_products", "sell_products"],
        "email": "sara@supermarket.com",
        "phone": "+5566778899",
        "employee_id": "EMP004"
    },
    
    # Stock Clerk - Inventory management
    "stock_khalid": {
        "password": "stock123",
        "name": "Khalid",
        "role": "stock_clerk",
        "store": "Main Branch",
        "department": "Inventory",
        "permissions": ["view_products", "add_products", "edit_products"],
        "email": "khalid@supermarket.com",
        "phone": "+9988776655",
        "employee_id": "EMP005"
    },
    
    # Accountant - Reports and analytics
    "accountant_layla": {
        "password": "account123",
        "name": "Layla",
        "role": "accountant",
        "store": "Head Office",
        "department": "Finance",
        "permissions": ["view_all", "view_reports", "view_sales", "view_inventory"],
        "email": "layla@supermarket.com",
        "phone": "+4433221100",
        "employee_id": "EMP006"
    }
}

# Role-based default permissions
ROLE_PERMISSIONS = {
    "admin": ["all"],
    "manager": ["view_all", "add_products", "edit_products", "sell_products", "view_reports", "manage_inventory"],
    "cashier": ["view_products", "sell_products"],
    "stock_clerk": ["view_products", "add_products", "edit_products"],
    "accountant": ["view_all", "view_reports", "view_sales", "view_inventory"]
}

def generate_token(username):
    """Generate JWT token for authenticated user"""
    if username not in STAFF_DATABASE:
        return None
    
    user = STAFF_DATABASE[username]
    
    # Token payload with user information
    payload = {
        "username": username,
        "name": user["name"],
        "role": user["role"],
        "store": user["store"],
        "department": user["department"],
        "permissions": user["permissions"],
        "employee_id": user["employee_id"],
        "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=8)  # 8-hour token
    }
    
    # Generate token
    token = jwt.encode(payload, SECRET_KEY, algorithm="HS256")
    return token

def verify_token(token):
    """Verify JWT token and return user data"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        
        # Check if user still exists in database
        if payload["username"] not in STAFF_DATABASE:
            return None
        
        return payload
    except jwt.ExpiredSignatureError:
        return None  # Token expired
    except jwt.InvalidTokenError:
        return None  # Invalid token
    except Exception as e:
        print(f"Token verification error: {e}")
        return None

def token_required(f):
    """Decorator to require valid JWT token"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = None
        
        # Get token from Authorization header
        if "Authorization" in request.headers:
            auth_header = request.headers["Authorization"]
            if auth_header.startswith("Bearer "):
                token = auth_header.split(" ")[1]
        
        # Get token from cookies (for web)
        if not token and "access_token" in request.cookies:
            token = request.cookies.get("access_token")
        
        # Get token from query parameters (for testing)
        if not token and request.args.get("token"):
            token = request.args.get("token")
        
        if not token:
            return jsonify({
                "success": False,
                "error": "Authentication token is missing",
                "code": "TOKEN_MISSING"
            }), 401
        
        # Verify token
        user_data = verify_token(token)
        if not user_data:
            return jsonify({
                "success": False,
                "error": "Invalid or expired token",
                "code": "TOKEN_INVALID"
            }), 401
        
        # Attach user data to request object
        request.user = user_data
        return f(*args, **kwargs)
    
    return decorated_function

def permission_required(permission):
    """Decorator to check specific permission"""
    def decorator(f):
        @wraps(f)
        @token_required
        def decorated_function(*args, **kwargs):
            user_permissions = request.user.get("permissions", [])
            
            # Admin has all permissions
            if "all" in user_permissions or request.user.get("role") == "admin":
                return f(*args, **kwargs)
            
            # Check specific permission
            if permission not in user_permissions:
                return jsonify({
                    "success": False,
                    "error": f"Insufficient permissions. Required: {permission}",
                    "user_permissions": user_permissions,
                    "user_role": request.user.get("role"),
                    "code": "PERMISSION_DENIED"
                }), 403
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def role_required(role):
    """Decorator to check specific role"""
    def decorator(f):
        @wraps(f)
        @token_required
        def decorated_function(*args, **kwargs):
            user_role = request.user.get("role")
            
            if user_role != role:
                return jsonify({
                    "success": False,
                    "error": f"Role required: {role}. Your role: {user_role}",
                    "code": "ROLE_REQUIRED"
                }), 403
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# Authentication routes functions
def auth_routes(app):
    """Register authentication routes"""
    
    @app.route("/api/auth/login", methods=["POST"])
    def login():
        """User login endpoint"""
        data = request.json
        
        if not data or "username" not in data or "password" not in data:
            return jsonify({
                "success": False,
                "error": "Username and password are required",
                "code": "INVALID_REQUEST"
            }), 400
        
        username = data["username"].strip()
        password = data["password"]
        
        # Check user credentials
        if username not in STAFF_DATABASE:
            return jsonify({
                "success": False,
                "error": "User not found",
                "code": "USER_NOT_FOUND"
            }), 404
        
        user = STAFF_DATABASE[username]
        
        if user["password"] != password:
            return jsonify({
                "success": False,
                "error": "Invalid password",
                "code": "INVALID_PASSWORD"
            }), 401
        
        # Generate token
        token = generate_token(username)
        
        if not token:
            return jsonify({
                "success": False,
                "error": "Failed to generate token",
                "code": "TOKEN_GENERATION_FAILED"
            }), 500
        
        # Prepare user info (without password)
        user_info = {
            "username": username,
            "name": user["name"],
            "role": user["role"],
            "store": user["store"],
            "department": user["department"],
            "permissions": user["permissions"],
            "email": user["email"],
            "phone": user["phone"],
            "employee_id": user["employee_id"]
        }
        
        # Log login activity
        print(f"[LOGIN] User '{username}' ({user['role']}) logged in from {request.remote_addr}")
        
        return jsonify({
            "success": True,
            "message": f"Welcome {user['name']} ({user['role']})",
            "token": token,
            "user": user_info,
            "token_expires_in": "8 hours"
        })
    
    @app.route("/api/auth/logout", methods=["POST"])
    @token_required
    def logout():
        """User logout endpoint (client should discard token)"""
        username = request.user.get("username")
        
        print(f"[LOGOUT] User '{username}' logged out")
        
        return jsonify({
            "success": True,
            "message": "Logged out successfully"
        })
    
    @app.route("/api/auth/profile", methods=["GET"])
    @token_required
    def get_profile():
        """Get current user profile"""
        return jsonify({
            "success": True,
            "user": request.user
        })
    
    @app.route("/api/auth/validate", methods=["GET"])
    @token_required
    def validate_token():
        """Validate token and return user info"""
        return jsonify({
            "success": True,
            "valid": True,
            "user": {
                "username": request.user.get("username"),
                "name": request.user.get("name"),
                "role": request.user.get("role"),
                "store": request.user.get("store")
            }
        })
    
    @app.route("/api/auth/staff/all", methods=["GET"])
    @token_required
    @permission_required("manage_staff")
    def get_all_staff():
        """Get all staff members (admin/manager only)"""
        staff_list = []
        
        for username, user_data in STAFF_DATABASE.items():
            # Don't include passwords
            staff_info = {
                "username": username,
                "name": user_data["name"],
                "role": user_data["role"],
                "store": user_data["store"],
                "department": user_data["department"],
                "email": user_data["email"],
                "phone": user_data["phone"],
                "employee_id": user_data["employee_id"],
                "permissions": user_data["permissions"]
            }
            staff_list.append(staff_info)
        
        return jsonify({
            "success": True,
            "count": len(staff_list),
            "staff": staff_list,
            "accessed_by": request.user.get("username")
        })
    
    @app.route("/api/auth/staff/add", methods=["POST"])
    @token_required
    @role_required("admin")  # Only admin can add staff
    def add_staff_member():
        """Add new staff member (admin only)"""
        data = request.json
        
        required_fields = ["username", "password", "name", "role", "store"]
        for field in required_fields:
            if field not in data:
                return jsonify({
                    "success": False,
                    "error": f"Missing field: {field}",
                    "code": "MISSING_FIELD"
                }), 400
        
        username = data["username"]
        
        # Check if username already exists
        if username in STAFF_DATABASE:
            return jsonify({
                "success": False,
                "error": f"Username '{username}' already exists",
                "code": "USERNAME_EXISTS"
            }), 400
        
        # Validate role
        if data["role"] not in ROLE_PERMISSIONS:
            return jsonify({
                "success": False,
                "error": f"Invalid role: {data['role']}",
                "valid_roles": list(ROLE_PERMISSIONS.keys()),
                "code": "INVALID_ROLE"
            }), 400
        
        # Create new staff member
        new_staff = {
            "password": data["password"],
            "name": data["name"],
            "role": data["role"],
            "store": data["store"],
            "department": data.get("department", "General"),
            "permissions": ROLE_PERMISSIONS.get(data["role"], []),
            "email": data.get("email", ""),
            "phone": data.get("phone", ""),
            "employee_id": data.get("employee_id", f"EMP{len(STAFF_DATABASE) + 1:03d}")
        }
        
        STAFF_DATABASE[username] = new_staff
        
        print(f"[STAFF_ADD] New staff added by {request.user.get('username')}: {username} ({data['role']})")
        
        return jsonify({
            "success": True,
            "message": f"Staff member '{data['name']}' added successfully",
            "username": username,
            "employee_id": new_staff["employee_id"]
        })
    
    @app.route("/api/auth/change-password", methods=["POST"])
    @token_required
    def change_password():
        """Change current user's password"""
        data = request.json
        
        if "current_password" not in data or "new_password" not in data:
            return jsonify({
                "success": False,
                "error": "Current password and new password are required",
                "code": "INVALID_REQUEST"
            }), 400
        
        username = request.user.get("username")
        
        # Verify current password
        if STAFF_DATABASE[username]["password"] != data["current_password"]:
            return jsonify({
                "success": False,
                "error": "Current password is incorrect",
                "code": "INCORRECT_PASSWORD"
            }), 401
        
        # Update password
        STAFF_DATABASE[username]["password"] = data["new_password"]
        
        print(f"[PASSWORD_CHANGE] User '{username}' changed password")
        
        return jsonify({
            "success": True,
            "message": "Password changed successfully"
        })
    
    @app.route("/api/auth/dashboard", methods=["GET"])
    @token_required
    def get_dashboard():
        """Get role-specific dashboard data"""
        user_role = request.user.get("role")
        
        dashboard_data = {
            "welcome_message": f"Welcome, {request.user.get('name')}",
            "role": user_role,
            "store": request.user.get("store"),
            "department": request.user.get("department"),
            "quick_actions": []
        }
        
        # Role-specific quick actions
        if user_role == "admin":
            dashboard_data["quick_actions"] = [
                {"name": "Manage Staff", "icon": "fa-users", "url": "#staff"},
                {"name": "View Reports", "icon": "fa-chart-bar", "url": "#reports"},
                {"name": "System Settings", "icon": "fa-cog", "url": "#settings"},
                {"name": "Inventory", "icon": "fa-boxes", "url": "#inventory"}
            ]
        elif user_role == "manager":
            dashboard_data["quick_actions"] = [
                {"name": "View Inventory", "icon": "fa-boxes", "url": "#inventory"},
                {"name": "Sales Report", "icon": "fa-chart-line", "url": "#sales"},
                {"name": "Expiry Alerts", "icon": "fa-exclamation-triangle", "url": "#expiry"},
                {"name": "Staff Overview", "icon": "fa-users", "url": "#staff"}
            ]
        elif user_role == "cashier":
            dashboard_data["quick_actions"] = [
                {"name": "Sell Products", "icon": "fa-cash-register", "url": "#sell"},
                {"name": "View Products", "icon": "fa-search", "url": "#products"},
                {"name": "Today's Sales", "icon": "fa-chart-pie", "url": "#today-sales"},
                {"name": "Quick Scan", "icon": "fa-barcode", "url": "#scan"}
            ]
        elif user_role == "stock_clerk":
            dashboard_data["quick_actions"] = [
                {"name": "Add Products", "icon": "fa-plus-circle", "url": "#add"},
                {"name": "View Inventory", "icon": "fa-boxes", "url": "#inventory"},
                {"name": "Restock", "icon": "fa-truck-loading", "url": "#restock"},
                {"name": "Expiry Check", "icon": "fa-calendar-times", "url": "#expiry"}
            ]
        
        return jsonify({
            "success": True,
            "dashboard": dashboard_data
        })
    
    return app