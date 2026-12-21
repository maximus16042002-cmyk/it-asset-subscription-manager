"""Allowed values for the enum-like columns.

These mirror the CHECK constraints in db/schema.sql. Using `str, Enum`
means FastAPI validates incoming values and lists the options in Swagger.
"""
from enum import Enum


class EmploymentStatus(str, Enum):
    ACTIVE = "Active"
    INACTIVE = "Inactive"


class AssetCategory(str, Enum):
    LAPTOP = "Laptop"
    DESKTOP = "Desktop"
    MOBILE_PHONE = "Mobile Phone"
    MONITOR = "Monitor"
    NETWORKING_EQUIPMENT = "Networking Equipment"
    ACCESSORIES = "Accessories"
    OTHER = "Other"


class AssetStatus(str, Enum):
    AVAILABLE = "Available"
    ASSIGNED = "Assigned"
    UNDER_MAINTENANCE = "Under Maintenance"
    RETIRED = "Retired"


class SubscriptionCategory(str, Enum):
    PRODUCTIVITY = "Productivity Software"
    CLOUD = "Cloud Infrastructure"
    AI = "Artificial Intelligence"
    DEVELOPER_TOOLS = "Developer Tools"
    SECURITY = "Security"
    DOMAIN_HOSTING = "Domain and Hosting"
    COMMUNICATION = "Communication"
    OTHER = "Other"


class BillingCycle(str, Enum):
    MONTHLY = "Monthly"
    QUARTERLY = "Quarterly"
    HALF_YEARLY = "Half-Yearly"
    YEARLY = "Yearly"


class SubscriptionStatus(str, Enum):
    ACTIVE = "Active"
    EXPIRED = "Expired"
    CANCELLED = "Cancelled"


class SortOrder(str, Enum):
    ASC = "asc"
    DESC = "desc"


class UserRole(str, Enum):
    ADMIN = "Admin"    # can create and change everything
    VIEWER = "Viewer"  # can only read
