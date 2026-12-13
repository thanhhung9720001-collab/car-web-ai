import logging
import re
from pathlib import Path
from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, Request, Depends, Query, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from jwt.exceptions import InvalidTokenError
from sqlalchemy import func, select, case
from sqlalchemy.orm import Session

from app.core.security import decode_token
from app.db.session import get_db
from app.models.car import Car
from app.models.sale import Sale
from app.models.customer import Customer  
from app.models.assistant_chat import AssistantConversation, AssistantMessage
from app.services.currency_service import inr_to_vnd
from app.services.llm_service import ask_gemini
from app.schemas.assistant import AssistantQuestion

router = APIRouter()
templates = Jinja2Templates(
    directory=Path(__file__).resolve().parents[2] / "templates"
)


def _resolve_report_range(
    start_date: date | None,
    end_date: date | None,
) -> tuple[date, date]:
    today = date.today()
    default_index = today.year * 12 + today.month - 1 - 5
    default_start = date(default_index // 12, default_index % 12 + 1, 1)
    start_date = start_date or default_start
    end_date = end_date or today
    if start_date > end_date:
        raise HTTPException(status_code=422, detail="Ngày bắt đầu phải trước ngày kết thúc.")
    return start_date, end_date

@router.get("/dashboard", response_class=HTMLResponse)
def dashboard_page(request: Request):
    token = request.cookies.get("access_token")
    if not token:
        return RedirectResponse(url="/login", status_code=303)

    try:
        decode_token(token)
    except InvalidTokenError:
        return RedirectResponse(url="/login", status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={},
    )

@router.get("/dashboard/data/summary")
def dashboard_summary(
    request: Request,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    db: Session = Depends(get_db),
):
    token = request.cookies.get("access_token")
    if not token:
        return RedirectResponse(url="/login", status_code=303)

    try:
        decode_token(token)
    except InvalidTokenError:
        return RedirectResponse(url="/login", status_code=303)

    start_date, end_date = _resolve_report_range(start_date, end_date)

    totals = db.execute(
        select(
            func.coalesce(func.sum(Sale.sale_price), 0),
            func.coalesce(
                func.sum(
                    Sale.sale_price - Sale.cost_price - func.coalesce(Sale.direct_cost, 0)
                ),
                0,
            ),
            func.count(Sale.id),
        ).where(Sale.sold_on.between(start_date, end_date))
    ).one()

    stock_count = db.scalar(
        select(func.count(Car.id)).where(
            Car.stock_status.in_(["available", "reserved"])
        )
    ) or 0

    return {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "revenue_vnd": inr_to_vnd(totals[0]),
        "gross_profit_vnd": inr_to_vnd(totals[1]),
        "sold_count": totals[2],
        "stock_count": stock_count,
    }

@router.get("/dashboard/data/monthly")
def dashboard_monthly(
    request: Request,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    granularity: Literal["day", "month"] = Query(default="month"),
    db: Session = Depends(get_db),
):
    token = request.cookies.get("access_token")
    if not token:
        return RedirectResponse(url="/login", status_code=303)

    try:
        decode_token(token)
    except InvalidTokenError:
        return RedirectResponse(url="/login", status_code=303)

    start_date, end_date = _resolve_report_range(start_date, end_date)
    if granularity == "day" and (end_date - start_date).days > 366:
        raise HTTPException(
            status_code=422,
            detail="Báo cáo theo ngày chỉ hỗ trợ tối đa 367 ngày. Hãy chọn gom theo tháng.",
        )

    profit_expr = (
        Sale.sale_price - Sale.cost_price - func.coalesce(Sale.direct_cost, 0)
    )
    if granularity == "month":
        year_expr = func.extract("year", Sale.sold_on)
        month_expr = func.extract("month", Sale.sold_on)
        rows = db.execute(
            select(
                year_expr,
                month_expr,
                func.sum(Sale.sale_price),
                func.sum(profit_expr),
                func.count(Sale.id),
            )
            .where(Sale.sold_on.between(start_date, end_date))
            .group_by(year_expr, month_expr)
            .order_by(year_expr, month_expr)
        ).all()
        values = {
            (int(year), int(month)): (revenue, profit, count)
            for year, month, revenue, profit, count in rows
        }
        first_index = start_date.year * 12 + start_date.month - 1
        last_index = end_date.year * 12 + end_date.month - 1
        series = []
        for index in range(first_index, last_index + 1):
            year, month_zero = divmod(index, 12)
            month = month_zero + 1
            revenue, profit, count = values.get((year, month), (0, 0, 0))
            series.append({
                "label": f"{month:02d}/{year}",
                "revenue_vnd": inr_to_vnd(revenue) or 0,
                "gross_profit_vnd": inr_to_vnd(profit) or 0,
                "sold_count": count,
            })
    else:
        rows = db.execute(
            select(
                Sale.sold_on,
                func.sum(Sale.sale_price),
                func.sum(profit_expr),
                func.count(Sale.id),
            )
            .where(Sale.sold_on.between(start_date, end_date))
            .group_by(Sale.sold_on)
            .order_by(Sale.sold_on)
        ).all()
        values = {
            sold_on: (revenue, profit, count)
            for sold_on, revenue, profit, count in rows
        }
        series = []
        for offset in range((end_date - start_date).days + 1):
            current_day = start_date + timedelta(days=offset)
            revenue, profit, count = values.get(current_day, (0, 0, 0))
            series.append({
                "label": current_day.strftime("%d/%m/%Y"),
                "revenue_vnd": inr_to_vnd(revenue) or 0,
                "gross_profit_vnd": inr_to_vnd(profit) or 0,
                "sold_count": count,
            })

    return {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "granularity": granularity,
        "series": series,
    }

@router.get("/dashboard/data/inventory")
def dashboard_inventory(
    request: Request,
    db: Session = Depends(get_db),
):
    token = request.cookies.get("access_token")
    if not token:
        return RedirectResponse(url="/login", status_code=303)

    try:
        decode_token(token)
    except InvalidTokenError:
        return RedirectResponse(url="/login", status_code=303)

    today = date.today()
    statuses = ["available", "reserved", "sold"]

    status_rows = db.execute(
        select(Car.stock_status, func.count(Car.id))
        .where(Car.stock_status.in_(statuses))
        .group_by(Car.stock_status)
    ).all()
    status_counts = dict(status_rows)
    total_car_records = db.scalar(select(func.count(Car.id))) or 0
    unclassified_count = total_car_records - sum(status_counts.values())

    age_bucket = case(
        (Car.stocked_on.is_(None), "Chưa có ngày nhập"),
        (Car.stocked_on >= today - timedelta(days=30), "0–30 ngày"),
        (Car.stocked_on >= today - timedelta(days=60), "31–60 ngày"),
        (Car.stocked_on >= today - timedelta(days=90), "61–90 ngày"),
        else_="Trên 90 ngày",
    ).label("age_bucket")

    age_rows = db.execute(
        select(age_bucket, func.count(Car.id))
        .where(Car.stock_status.in_(["available", "reserved"]))
        .group_by(age_bucket)
    ).all()
    age_counts = dict(age_rows)

    return {
        "stock_status": [
            {"label": "Có sẵn", "count": status_counts.get("available", 0)},
            {"label": "Đã giữ chỗ", "count": status_counts.get("reserved", 0)},
            {"label": "Đã bán", "count": status_counts.get("sold", 0)},
            {"label": "Chưa phân loại", "count": unclassified_count},
        ],
        "stock_age": [
            {"label": label, "count": age_counts.get(label, 0)}
            for label in [
                "0–30 ngày",
                "31–60 ngày",
                "61–90 ngày",
                "Trên 90 ngày",
                "Chưa có ngày nhập",
            ]
        ],
    }

# Lấy ngày từ câu hỏi
def _extract_requested_date(question: str) -> date | None:
    text = question.lower()
    patterns = [
        (r"ngày\s+đầu\s+năm\s+(\d{4})", "new_year"),
        (r"ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})", "vn"),
        (r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", "iso"),
        (r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b", "short"),
    ]

    for pattern, date_format in patterns:
        match = re.search(pattern, text)
        if not match:
            continue
        try:
            if date_format == "new_year":
                return date(int(match.group(1)), 1, 1)
            if date_format == "vn":
                day, month, year = map(int, match.groups())
            elif date_format == "iso":
                year, month, day = map(int, match.groups())
            else:
                day, month, year = map(int, match.groups())
            return date(year, month, day)
        except ValueError:
            return None
    return None

# Xử lý chat dashboard
@router.post("/dashboard/assistant/chat")
def dashboard_assistant_chat(
    payload: AssistantQuestion,
    request: Request,
    db: Session = Depends(get_db),
):
    token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(status_code=401, detail="Bạn cần đăng nhập.")

    try:
        user_id = int(decode_token(token)["sub"])
    except (InvalidTokenError, KeyError, TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Phiên đăng nhập không hợp lệ.")

    if payload.conversation_id is None:
        conversation = db.scalar(
            select(AssistantConversation)
            .where(AssistantConversation.user_id == user_id)
            .order_by(AssistantConversation.id.desc())
            .limit(1)
        )
        if conversation is None:
            conversation = AssistantConversation(user_id=user_id)
            db.add(conversation)
            db.flush()
    else:
        conversation = db.scalar(
            select(AssistantConversation).where(
                AssistantConversation.id == payload.conversation_id,
                AssistantConversation.user_id == user_id,
            )
        )
        if conversation is None:
            raise HTTPException(
                status_code=404,
                detail="Không tìm thấy cuộc trò chuyện.",
            )

    history_rows = list(
        db.scalars(
            select(AssistantMessage)
            .where(AssistantMessage.conversation_id == conversation.id)
            .order_by(AssistantMessage.id.desc())
            .limit(10)
        ).all()
    )
    history_rows.reverse()

    history_text = "\n".join(
        f"{'Người dùng' if item.role == 'user' else 'Trợ lý'}: {item.content}"
        for item in history_rows
    ) or "Chưa có tin nhắn trước."

    # Lưu câu hỏi người dùng
    db.add(
        AssistantMessage(
            conversation_id=conversation.id,
            role="user",
            content=payload.question,
        )
    )
    db.commit()

    today = date.today()

    # Thống kê tồn kho
    status_rows = db.execute(
        select(Car.stock_status, func.count(Car.id))
        .group_by(Car.stock_status)
    ).all()
    status_labels = {
        "available": "có sẵn",
        "reserved": "đang giữ chỗ",
        "sold": "đã bán",
        None: "chưa phân loại",
    }
    inventory_text = "; ".join(
        f"{status_labels.get(status, status or 'không xác định')}: {count} xe"
        for status, count in status_rows
    ) or "chưa có dữ liệu xe"
    total_cars = db.scalar(select(func.count(Car.id))) or 0

    age_bucket = case(
        (Car.stocked_on.is_(None), "chưa có ngày nhập"),
        (Car.stocked_on >= today - timedelta(days=30), "0-30 ngày"),
        (Car.stocked_on >= today - timedelta(days=60), "31-60 ngày"),
        (Car.stocked_on >= today - timedelta(days=90), "61-90 ngày"),
        else_="trên 90 ngày",
    )
    age_rows = db.execute(
        select(age_bucket, func.count(Car.id))
        .where(Car.stock_status.in_(["available", "reserved"]))
        .group_by(age_bucket)
    ).all()
    inventory_age_text = "; ".join(
        f"{label}: {count} xe" for label, count in age_rows
    ) or "chưa có dữ liệu tuổi tồn kho"

    # Thống kê bán hàng
    profit_expr = Sale.sale_price - Sale.cost_price - func.coalesce(Sale.direct_cost, 0)
    sales_row = db.execute(
        select(
            func.count(Sale.id),
            func.coalesce(func.sum(Sale.sale_price), 0),
            func.coalesce(func.sum(profit_expr), 0),
        )
    ).one()
    sales_count, revenue_inr, profit_inr = sales_row
    sales_text = (
        f"{sales_count} giao dịch; doanh thu {inr_to_vnd(revenue_inr):,} VND; "
        f"lãi gộp {inr_to_vnd(profit_inr):,} VND"
    )

    requested_date = _extract_requested_date(payload.question)
    requested_day_text = "Chưa nhận diện được ngày cụ thể trong câu hỏi."
    if requested_date:
        day_row = db.execute(
            select(
                func.count(Sale.id),
                func.coalesce(func.sum(Sale.sale_price), 0),
                func.coalesce(func.sum(profit_expr), 0),
            ).where(Sale.sold_on == requested_date)
        ).one()
        day_count, day_revenue, day_profit = day_row
        requested_day_text = (
            f"{requested_date.isoformat()}: {day_count} giao dịch được ghi nhận; "
            f"doanh thu {inr_to_vnd(day_revenue):,} VND; "
            f"lãi gộp {inr_to_vnd(day_profit):,} VND"
        )
    start_date, end_date = _resolve_report_range(payload.start_date, payload.end_date)
    if payload.granularity == "day" and (end_date - start_date).days > 366:
        raise HTTPException(
            status_code=422,
            detail="Báo cáo theo ngày chỉ hỗ trợ tối đa 367 ngày. Hãy chọn gom theo tháng.",
        )

    if payload.granularity == "month":
        year_expr = func.extract("year", Sale.sold_on)
        month_expr = func.extract("month", Sale.sold_on)
        period_rows = db.execute(
            select(
                year_expr,
                month_expr,
                func.count(Sale.id),
                func.sum(Sale.sale_price),
                func.sum(profit_expr),
            )
            .where(Sale.sold_on.between(start_date, end_date))
            .group_by(year_expr, month_expr)
            .order_by(year_expr, month_expr)
        ).all()
        period_values = {
            (int(year), int(month)): (count, revenue, profit)
            for year, month, count, revenue, profit in period_rows
        }
        first_index = start_date.year * 12 + start_date.month - 1
        last_index = end_date.year * 12 + end_date.month - 1
        period_lines = []
        for index in range(first_index, last_index + 1):
            year, month_zero = divmod(index, 12)
            month = month_zero + 1
            count, revenue, profit = period_values.get((year, month), (0, 0, 0))
            period_lines.append(
                f"{month:02d}/{year}: {count} giao dịch, "
                f"doanh thu {inr_to_vnd(revenue):,} VND, "
                f"lãi gộp {inr_to_vnd(profit):,} VND"
            )
    else:
        period_rows = db.execute(
            select(
                Sale.sold_on,
                func.count(Sale.id),
                func.sum(Sale.sale_price),
                func.sum(profit_expr),
            )
            .where(Sale.sold_on.between(start_date, end_date))
            .group_by(Sale.sold_on)
            .order_by(Sale.sold_on)
        ).all()
        period_values = {
            sold_on: (count, revenue, profit)
            for sold_on, count, revenue, profit in period_rows
        }
        period_lines = []
        for offset in range((end_date - start_date).days + 1):
            current_day = start_date + timedelta(days=offset)
            count, revenue, profit = period_values.get(current_day, (0, 0, 0))
            period_lines.append(
                f"{current_day.strftime('%d/%m/%Y')}: {count} giao dịch, "
                f"doanh thu {inr_to_vnd(revenue):,} VND, "
                f"lãi gộp {inr_to_vnd(profit):,} VND"
            )
    period_sales_text = "; ".join(period_lines)
    granularity_label = "ngày" if payload.granularity == "day" else "tháng"

    top_model_rows = db.execute(
        select(Car.name, func.count(Sale.id), func.sum(Sale.sale_price))
        .join(Sale, Sale.car_id == Car.id)
        .group_by(Car.name)
        .order_by(func.count(Sale.id).desc(), func.sum(Sale.sale_price).desc())
        .limit(5)
    ).all()
    top_models_text = "; ".join(
        f"{name or 'chưa có tên'}: {count} xe, "
        f"doanh thu {inr_to_vnd(revenue):,} VND"
        for name, count, revenue in top_model_rows
    ) or "chưa có giao dịch để xếp hạng mẫu xe"

    # Thống kê khách hàng
    customer_count = db.scalar(select(func.count(Customer.id))) or 0
    customers_with_sale = db.scalar(
        select(func.count(func.distinct(Sale.customer_id)))
    ) or 0
    repeat_customers_query = (
        select(Sale.customer_id)
        .group_by(Sale.customer_id)
        .having(func.count(Sale.id) > 1)
        .subquery()
    )
    repeat_customers = db.scalar(
        select(func.count()).select_from(repeat_customers_query)
    ) or 0
    customer_text = (
        f"{customer_count} khách đã lưu; {customers_with_sale} khách đã mua; "
        f"{repeat_customers} khách có nhiều hơn một giao dịch"
    )

    occupation_rows = db.execute(
        select(
            Customer.occupation,
            func.count(func.distinct(Customer.id)),
            func.count(Sale.id),
        )
        .outerjoin(Sale, Sale.customer_id == Customer.id)
        .group_by(Customer.occupation)
        .order_by(func.count(Sale.id).desc())
        .limit(10)
    ).all()
    occupation_text = "; ".join(
        f"{occupation or 'chưa cập nhật'}: {customer_count} khách, "
        f"{sale_count} giao dịch"
        for occupation, customer_count, sale_count in occupation_rows
    ) or "chưa có dữ liệu nghề nghiệp"

    income_rows = db.execute(
        select(
            Customer.monthly_income_range,
            func.count(func.distinct(Customer.id)),
            func.count(Sale.id),
        )
        .outerjoin(Sale, Sale.customer_id == Customer.id)
        .group_by(Customer.monthly_income_range)
        .order_by(func.count(Sale.id).desc())
        .limit(10)
    ).all()
    income_text = "; ".join(
        f"{income or 'chưa cập nhật'}: {customer_count} khách, "
        f"{sale_count} giao dịch"
        for income, customer_count, sale_count in income_rows
    ) or "chưa có dữ liệu thu nhập"

    # Tạo prompt phân tích
    prompt = f"""
        Vai trò:
        Bạn là trợ lý phân tích kinh doanh cho cửa hàng xe.

        Quy tắc:
        - Chỉ dùng số liệu trong ngữ cảnh; không bịa số hoặc nói như thể đã đọc toàn bộ database.
        - Nếu số liệu không đủ, hãy nói rõ phần còn thiếu.
        - Khi đề xuất, nêu số liệu làm căn cứ và tách sự kiện khỏi nhận định.
        - Không suy ra quan hệ nhân quả từ nhóm nghề nghiệp hoặc thu nhập.
        - Không tiết lộ hay suy đoán thông tin cá nhân của khách hàng.
        - Không tạo SQL, không sửa database và không thực hiện thao tác thay người dùng.
        - Trả lời bằng tiếng Việt, ngắn gọn, dễ hiểu.

        Phạm vi số liệu:
        - Tồn kho: {total_cars} bản ghi xe; tuổi tồn kho chỉ tính xe có sẵn/đang giữ chỗ.
        - Tổng giao dịch, doanh thu, lãi gộp và xếp hạng mẫu xe: toàn bộ dữ liệu hiện có.
- Doanh thu, lãi gộp và số xe bán trong khoảng {start_date.isoformat()} đến {end_date.isoformat()}, gom theo {granularity_label}.
        - Khách hàng và nhóm nghề nghiệp/thu nhập: toàn bộ dữ liệu hiện có; nhóm chỉ hiện tối đa 10 mục.
        - Các giá trị tiền đã được quy đổi sang VND.

        Dữ liệu tổng hợp:
        - Xe theo trạng thái: {inventory_text}
        - Tuổi xe trong kho: {inventory_age_text}
        - Tổng quan bán hàng: {sales_text}
        - Bán hàng theo {granularity_label}: {period_sales_text}
        - 5 mẫu xe có nhiều giao dịch nhất: {top_models_text}
        - Khách hàng: {customer_text}
        - Theo nghề nghiệp: {occupation_text}
        - Theo mức thu nhập: {income_text}

        Dữ liệu truy vấn theo ngày cụ thể: {requested_day_text}

        Lịch sử trò chuyện trước câu hỏi hiện tại:
        {history_text}

        Câu hỏi người dùng:
        {payload.question}
        """

    try:
        answer = ask_gemini(prompt)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logging.exception("Gemini assistant request failed")
        raise HTTPException(
            status_code=502,
            detail="Không kết nối được Gemini. Kiểm tra GEMINI_API_KEY, quyền truy cập API và log của service.",
        ) from exc

    db.add(
        AssistantMessage(
            conversation_id=conversation.id,
            role="assistant",
            content=answer,
        )
    )
    db.commit()
    return {"answer": answer}

@router.get("/dashboard/assistant/history")
def dashboard_assistant_history(
    request: Request,
    conversation_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
):
    token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(status_code=401, detail="Bạn cần đăng nhập.")

    try:
        user_id = int(decode_token(token)["sub"])
    except (InvalidTokenError, KeyError, TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Phiên đăng nhập không hợp lệ.")


    if conversation_id is None:
        conversation = db.scalar(
            select(AssistantConversation)
            .where(AssistantConversation.user_id == user_id)
            .order_by(AssistantConversation.id.desc())
            .limit(1)
        )
    else:
        conversation = db.scalar(
            select(AssistantConversation).where(
                AssistantConversation.id == conversation_id,
                AssistantConversation.user_id == user_id,
            )
        )

        if conversation is None:
            raise HTTPException(
                status_code=404,
                detail="Không tìm thấy cuộc trò chuyện.",
            )

    if conversation is None:
        return {"messages": []}

    rows = list(
        db.scalars(
            select(AssistantMessage)
            .where(AssistantMessage.conversation_id == conversation.id)
            .order_by(
                AssistantMessage.created_at.desc(),
                AssistantMessage.id.desc(),
            )
            .limit(100)
        ).all()
    )
    rows.reverse()

    return {
        "messages": [
            {"role": message.role, "content": message.content}
            for message in rows
        ]
    }

@router.get("/dashboard/assistant/conversations")
def dashboard_assistant_conversations(
    request: Request,
    db: Session = Depends(get_db),
):
    token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(status_code=401, detail="Bạn cần đăng nhập.")

    try:
        user_id = int(decode_token(token)["sub"])
    except (InvalidTokenError, KeyError, TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Phiên đăng nhập không hợp lệ.")

    latest_messages = (
        select(
            AssistantMessage.conversation_id,
            func.max(AssistantMessage.id).label("last_message_id"),
        )
        .group_by(AssistantMessage.conversation_id)
        .subquery()
    )
    conversations = db.scalars(
        select(AssistantConversation)
        .outerjoin(
            latest_messages,
            latest_messages.c.conversation_id == AssistantConversation.id,
        )
        .where(AssistantConversation.user_id == user_id)
        .order_by(
            latest_messages.c.last_message_id.desc().nullslast(),
            AssistantConversation.id.desc(),
        )
    ).all()

    items = []
    for conversation in conversations:
        first_question = db.scalar(
            select(AssistantMessage.content)
            .where(
                AssistantMessage.conversation_id == conversation.id,
                AssistantMessage.role == "user",
            )
            .order_by(AssistantMessage.id.asc())
            .limit(1)
        )

        raw_title = (first_question or "").strip()
        title = raw_title.splitlines()[0] if raw_title else "Cuộc trò chuyện mới"
        if len(title) > 45:
            title = title[:45] + "…"

        items.append({"id": conversation.id, "title": title})

    return {"conversations": items}

@router.post("/dashboard/assistant/conversations", status_code=201)
def create_assistant_conversation(
    request: Request,
    db: Session = Depends(get_db),
):
    token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(status_code=401, detail="Bạn cần đăng nhập.")

    try:
        user_id = int(decode_token(token)["sub"])
    except (InvalidTokenError, KeyError, TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Phiên đăng nhập không hợp lệ.")

    conversation = AssistantConversation(user_id=user_id)
    db.add(conversation)
    db.commit()
    db.refresh(conversation)

    return {"id": conversation.id, "title": "Cuộc trò chuyện mới"}
