"""مسارات الـ API مقسمة حسب نوع المستخدم."""
from .public import bp as public_bp
from .customer import bp as customer_bp
from .pharmacy import bp as pharmacy_bp
from .admin import bp as admin_bp

ALL_BLUEPRINTS = (public_bp, customer_bp, pharmacy_bp, admin_bp)
