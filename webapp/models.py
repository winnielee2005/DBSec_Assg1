from flask_login import UserMixin
from . import db


class Role(db.Model):
    __tablename__ = "Roles"
    __table_args__ = {"schema": "dbo"}

    RoleID = db.Column(db.Integer, primary_key=True)
    RoleName = db.Column(db.String(30), nullable=False, unique=True)

    users = db.relationship("User", back_populates="role")


class User(db.Model, UserMixin):
    __tablename__ = "Users"
    __table_args__ = {"schema": "dbo"}

    UserID = db.Column(db.Integer, primary_key=True)
    RoleID = db.Column(
        db.Integer,
        db.ForeignKey("dbo.Roles.RoleID"),
        nullable=False
    )
    Username = db.Column(db.String(60), nullable=False, unique=True)
    PasswordHash = db.Column(db.String(255), nullable=False)
    IsActive = db.Column(db.Boolean, nullable=False, default=True, server_default=db.text("1"))
    CreatedAt = db.Column(
        db.DateTime,
        nullable=False,
        server_default=db.text("SYSUTCDATETIME()")
    )

    role = db.relationship("Role", back_populates="users")
    customer_profile = db.relationship(
        "CustomerProfile",
        back_populates="user",
        uselist=False
    )
    staff_profile = db.relationship(
        "StaffProfile",
        back_populates="user",
        uselist=False
    )

    def get_id(self):
        return str(self.UserID)

    @property
    def is_active(self):
        return bool(self.IsActive)

    @property
    def role_name(self):
        return self.role.RoleName if self.role else None


class CustomerProfile(db.Model):
    __tablename__ = "Customer_Profile"
    __table_args__ = {"schema": "dbo"}

    CustomerID = db.Column(db.Integer, primary_key=True)
    UserID = db.Column(
        db.Integer,
        db.ForeignKey("dbo.Users.UserID"),
        nullable=False,
        unique=True
    )
    FullName = db.Column(db.String(120), nullable=False)
    Email = db.Column(db.String(150), nullable=False, unique=True)
    Phone = db.Column(db.String(30), nullable=False)

    user = db.relationship("User", back_populates="customer_profile")


class StaffProfile(db.Model):
    __tablename__ = "Staff_Profile"
    __table_args__ = {"schema": "dbo"}

    StaffID = db.Column(db.Integer, primary_key=True)
    UserID = db.Column(
        db.Integer,
        db.ForeignKey("dbo.Users.UserID"),
        nullable=False,
        unique=True
    )
    FullName = db.Column(db.String(120), nullable=False)
    Department = db.Column(db.String(80), nullable=False)
    Shift = db.Column(db.String(40), nullable=False)

    user = db.relationship("User", back_populates="staff_profile")
