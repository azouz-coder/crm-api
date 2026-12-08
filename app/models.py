from sqlalchemy import CheckConstraint, Float, ForeignKey, Integer, String, Text, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


# The tables below match the original SQLite schema,
# so an existing crm_system.db keeps working.


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('admin', 'sales', 'support')"),
        CheckConstraint("is_active IN (0, 1)"),
        CheckConstraint("is_verified IN (0, 1)"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    email: Mapped[str] = mapped_column(Text, unique=True)
    password: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(Text)
    is_active: Mapped[int] = mapped_column(Integer, server_default=text("1"))
    created_at: Mapped[str] = mapped_column(
        String, server_default=text("CURRENT_TIMESTAMP")
    )
    is_verified: Mapped[int] = mapped_column(Integer, server_default=text("0"))


class Customer(Base):
    __tablename__ = "customers"
    __table_args__ = (
        CheckConstraint("status IN ('lead', 'active', 'inactive')"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    email: Mapped[str] = mapped_column(Text, unique=True)
    phone: Mapped[str] = mapped_column(Text)
    company: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(
        String, server_default=text("CURRENT_TIMESTAMP")
    )
    file: Mapped[str | None] = mapped_column(Text)


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("amount >= 0"),
        CheckConstraint(
            "status IN ('pending', 'processing', 'completed', 'cancelled')"
        ),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="CASCADE")
    )
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    amount: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(
        String, server_default=text("CURRENT_TIMESTAMP")
    )
    file: Mapped[str | None] = mapped_column(Text)


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    __table_args__ = (
        CheckConstraint("token_type = 'refresh'"),
        CheckConstraint("revoked IN (0, 1)"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    hash_refresh: Mapped[str] = mapped_column(Text, unique=True)
    token_type: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[str] = mapped_column(Text)
    create_at: Mapped[str] = mapped_column(Text)
    # Note: 1 means the token is still usable, 0 means it was revoked.
    revoked: Mapped[int] = mapped_column(Integer, server_default=text("1"))


class EmailVerification(Base):
    __tablename__ = "email_verifications"
    __table_args__ = (
        CheckConstraint("used IN (0, 1)"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    token_hash: Mapped[str] = mapped_column(Text, unique=True)
    expires_at: Mapped[str] = mapped_column(Text)
    used: Mapped[int] = mapped_column(Integer, server_default=text("0"))


class PasswordReset(Base):
    __tablename__ = "password_resets"
    __table_args__ = (
        CheckConstraint("used IN (0, 1)"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    token_hash: Mapped[str] = mapped_column(Text, unique=True)
    expires_at: Mapped[str] = mapped_column(Text)
    used: Mapped[int] = mapped_column(Integer, server_default=text("0"))
