"""
seed_toeic.py — Populate DB với dữ liệu TOEIC mẫu
Chạy: python seed_toeic.py

Dữ liệu:
  - 30 từ vựng TOEIC (business, office, finance, travel)
  - 15 câu hỏi Part 5 (Grammar Cloze)
  - 2 passages Part 6 (Text Completion)
  - 2 passages Part 7 (Reading Comprehension)
"""
import os
import sys
import uuid
from datetime import datetime

from dotenv import load_dotenv
load_dotenv()

from pymongo import MongoClient

MONGO_URI = os.getenv("MONGO_URI")
if not MONGO_URI:
    print("ERROR: MONGO_URI not set in .env"); sys.exit(1)

client = MongoClient(MONGO_URI)
db = client.vocabflow_user
now = datetime.utcnow()


# ── TOEIC Vocabulary ──────────────────────────────────────────────────────────

VOCAB = [
    # Business
    {"word": "accommodate", "ipa": "/əˈkɒmədeɪt/", "type": "verb",
     "meaning": "điều chỉnh, phù hợp với nhu cầu",
     "example_en": "The hotel can accommodate up to 300 guests.",
     "example_vi": "Khách sạn có thể chứa tới 300 khách.",
     "difficulty": 2, "topics": ["business", "travel"], "parts": [5, 7]},

    {"word": "acquisition", "ipa": "/ˌækwɪˈzɪʃən/", "type": "noun",
     "meaning": "sự mua lại (công ty), thâu tóm",
     "example_en": "The acquisition of the company cost $5 million.",
     "example_vi": "Việc mua lại công ty tiêu tốn 5 triệu đô.",
     "difficulty": 3, "topics": ["finance", "business"], "parts": [5, 7]},

    {"word": "allocate", "ipa": "/ˈæləkeɪt/", "type": "verb",
     "meaning": "phân bổ, phân chia nguồn lực",
     "example_en": "The manager allocated funds to each department.",
     "example_vi": "Người quản lý phân bổ ngân sách cho từng phòng ban.",
     "difficulty": 2, "topics": ["finance", "office"], "parts": [5, 6]},

    {"word": "amendment", "ipa": "/əˈmendmənt/", "type": "noun",
     "meaning": "sự sửa đổi, bổ sung (văn bản, hợp đồng)",
     "example_en": "The contract amendment was signed by both parties.",
     "example_vi": "Bản sửa đổi hợp đồng đã được cả hai bên ký.",
     "difficulty": 3, "topics": ["business", "law"], "parts": [5, 7]},

    {"word": "collaborate", "ipa": "/kəˈlæbəreɪt/", "type": "verb",
     "meaning": "cộng tác, hợp tác",
     "example_en": "The two companies agreed to collaborate on the project.",
     "example_vi": "Hai công ty đồng ý hợp tác trong dự án.",
     "difficulty": 2, "topics": ["business", "office"], "parts": [5, 6]},

    {"word": "compliance", "ipa": "/kəmˈplaɪəns/", "type": "noun",
     "meaning": "sự tuân thủ (quy định, luật pháp)",
     "example_en": "All employees must ensure compliance with safety regulations.",
     "example_vi": "Tất cả nhân viên phải đảm bảo tuân thủ quy định an toàn.",
     "difficulty": 3, "topics": ["business", "law"], "parts": [5, 7]},

    {"word": "consecutive", "ipa": "/kənˈsekjutɪv/", "type": "adjective",
     "meaning": "liên tiếp, liên tục",
     "example_en": "The store has been closed for three consecutive days.",
     "example_vi": "Cửa hàng đã đóng cửa ba ngày liên tiếp.",
     "difficulty": 2, "topics": ["general"], "parts": [5]},

    {"word": "deficit", "ipa": "/ˈdefɪsɪt/", "type": "noun",
     "meaning": "thâm hụt, thiếu hụt",
     "example_en": "The budget deficit has increased this year.",
     "example_vi": "Thâm hụt ngân sách đã tăng lên trong năm nay.",
     "difficulty": 3, "topics": ["finance"], "parts": [5, 7]},

    {"word": "delegate", "ipa": "/ˈdelɪɡeɪt/", "type": "verb",
     "meaning": "ủy quyền, giao phó nhiệm vụ",
     "example_en": "The CEO decided to delegate the task to the team leader.",
     "example_vi": "CEO quyết định giao nhiệm vụ cho trưởng nhóm.",
     "difficulty": 2, "topics": ["business", "office"], "parts": [5, 6]},

    {"word": "eligible", "ipa": "/ˈelɪdʒɪbəl/", "type": "adjective",
     "meaning": "đủ điều kiện, hợp lệ",
     "example_en": "Only employees who have worked for two years are eligible for the bonus.",
     "example_vi": "Chỉ những nhân viên đã làm việc hai năm mới đủ điều kiện nhận thưởng.",
     "difficulty": 2, "topics": ["hr", "business"], "parts": [5, 7]},

    # Office
    {"word": "expedite", "ipa": "/ˈekspɪdaɪt/", "type": "verb",
     "meaning": "đẩy nhanh tiến độ, thúc đẩy",
     "example_en": "We need to expedite the shipping process.",
     "example_vi": "Chúng ta cần đẩy nhanh quy trình vận chuyển.",
     "difficulty": 3, "topics": ["logistics", "office"], "parts": [5, 6]},

    {"word": "facilitate", "ipa": "/fəˈsɪlɪteɪt/", "type": "verb",
     "meaning": "tạo điều kiện, hỗ trợ, xúc tiến",
     "example_en": "The new software will facilitate communication between departments.",
     "example_vi": "Phần mềm mới sẽ tạo điều kiện giao tiếp giữa các phòng ban.",
     "difficulty": 2, "topics": ["technology", "office"], "parts": [5, 6]},

    {"word": "feasible", "ipa": "/ˈfiːzɪbəl/", "type": "adjective",
     "meaning": "khả thi, có thể thực hiện được",
     "example_en": "The project seems feasible within the given budget.",
     "example_vi": "Dự án có vẻ khả thi trong ngân sách đã cho.",
     "difficulty": 2, "topics": ["business"], "parts": [5, 7]},

    {"word": "inventory", "ipa": "/ˈɪnvəntri/", "type": "noun",
     "meaning": "hàng tồn kho, kiểm kê",
     "example_en": "The warehouse staff conducted an inventory check.",
     "example_vi": "Nhân viên kho hàng thực hiện kiểm kê hàng tồn.",
     "difficulty": 1, "topics": ["logistics", "office"], "parts": [5, 6]},

    {"word": "negotiate", "ipa": "/nɪˈɡoʊʃieɪt/", "type": "verb",
     "meaning": "đàm phán, thương lượng",
     "example_en": "The sales team will negotiate the contract terms.",
     "example_vi": "Nhóm bán hàng sẽ đàm phán các điều khoản hợp đồng.",
     "difficulty": 1, "topics": ["business", "finance"], "parts": [5, 6, 7]},

    # Finance
    {"word": "outsource", "ipa": "/ˈaʊtsɔːrs/", "type": "verb",
     "meaning": "thuê ngoài, gia công bên ngoài",
     "example_en": "Many companies outsource their IT support.",
     "example_vi": "Nhiều công ty thuê ngoài bộ phận hỗ trợ IT.",
     "difficulty": 1, "topics": ["business", "hr"], "parts": [5, 7]},

    {"word": "profitable", "ipa": "/ˈprɒfɪtəbəl/", "type": "adjective",
     "meaning": "có lãi, sinh lời",
     "example_en": "The new product line proved to be very profitable.",
     "example_vi": "Dòng sản phẩm mới tỏ ra rất có lãi.",
     "difficulty": 1, "topics": ["finance", "business"], "parts": [5, 7]},

    {"word": "reimbursement", "ipa": "/ˌriːɪmˈbɜːrsmənt/", "type": "noun",
     "meaning": "sự hoàn tiền, bồi hoàn chi phí",
     "example_en": "Submit your receipts for travel reimbursement.",
     "example_vi": "Nộp biên lai để được hoàn tiền đi lại.",
     "difficulty": 3, "topics": ["finance", "hr"], "parts": [5, 6]},

    {"word": "revenue", "ipa": "/ˈrevənjuː/", "type": "noun",
     "meaning": "doanh thu, thu nhập",
     "example_en": "The company's revenue increased by 20% last quarter.",
     "example_vi": "Doanh thu công ty tăng 20% trong quý vừa rồi.",
     "difficulty": 1, "topics": ["finance", "business"], "parts": [5, 7]},

    {"word": "subsidiary", "ipa": "/səbˈsɪdiəri/", "type": "noun",
     "meaning": "công ty con, chi nhánh",
     "example_en": "The subsidiary operates independently in Asia.",
     "example_vi": "Công ty con hoạt động độc lập tại châu Á.",
     "difficulty": 3, "topics": ["business", "finance"], "parts": [5, 7]},

    # Travel & General
    {"word": "itinerary", "ipa": "/aɪˈtɪnəreri/", "type": "noun",
     "meaning": "lịch trình chuyến đi",
     "example_en": "Please confirm the travel itinerary by Friday.",
     "example_vi": "Vui lòng xác nhận lịch trình chuyến đi trước thứ Sáu.",
     "difficulty": 2, "topics": ["travel"], "parts": [5, 7]},

    {"word": "mandatory", "ipa": "/ˈmændətɔːri/", "type": "adjective",
     "meaning": "bắt buộc, cưỡng chế",
     "example_en": "Attendance at the safety meeting is mandatory.",
     "example_vi": "Tham dự cuộc họp an toàn là bắt buộc.",
     "difficulty": 2, "topics": ["general", "hr"], "parts": [5, 6]},

    {"word": "preliminary", "ipa": "/prɪˈlɪmɪneri/", "type": "adjective",
     "meaning": "sơ bộ, ban đầu",
     "example_en": "The preliminary results will be announced next week.",
     "example_vi": "Kết quả sơ bộ sẽ được công bố vào tuần tới.",
     "difficulty": 2, "topics": ["business", "general"], "parts": [5, 7]},

    {"word": "proceed", "ipa": "/prəˈsiːd/", "type": "verb",
     "meaning": "tiến hành, tiếp tục",
     "example_en": "We can proceed with the plan once the budget is approved.",
     "example_vi": "Chúng ta có thể tiến hành kế hoạch khi ngân sách được duyệt.",
     "difficulty": 1, "topics": ["business", "general"], "parts": [5, 6]},

    {"word": "productivity", "ipa": "/ˌprɒdʌkˈtɪvɪti/", "type": "noun",
     "meaning": "năng suất lao động",
     "example_en": "The new tools improved employee productivity significantly.",
     "example_vi": "Công cụ mới cải thiện đáng kể năng suất nhân viên.",
     "difficulty": 1, "topics": ["hr", "business"], "parts": [5, 7]},

    {"word": "quarterly", "ipa": "/ˈkwɔːrtərli/", "type": "adjective",
     "meaning": "hàng quý, theo quý",
     "example_en": "The quarterly report shows strong growth.",
     "example_vi": "Báo cáo hàng quý cho thấy tăng trưởng mạnh.",
     "difficulty": 1, "topics": ["finance"], "parts": [5, 7]},

    {"word": "recruitment", "ipa": "/rɪˈkruːtmənt/", "type": "noun",
     "meaning": "tuyển dụng nhân sự",
     "example_en": "The recruitment process takes about four weeks.",
     "example_vi": "Quy trình tuyển dụng mất khoảng bốn tuần.",
     "difficulty": 1, "topics": ["hr"], "parts": [5, 6]},

    {"word": "regulate", "ipa": "/ˈreɡjuleɪt/", "type": "verb",
     "meaning": "điều tiết, quản lý, quy định",
     "example_en": "The government regulates food safety standards.",
     "example_vi": "Chính phủ điều tiết các tiêu chuẩn an toàn thực phẩm.",
     "difficulty": 2, "topics": ["law", "business"], "parts": [5, 7]},

    {"word": "sustainable", "ipa": "/səˈsteɪnəbəl/", "type": "adjective",
     "meaning": "bền vững, có thể duy trì lâu dài",
     "example_en": "The company aims for sustainable growth.",
     "example_vi": "Công ty hướng tới tăng trưởng bền vững.",
     "difficulty": 2, "topics": ["environment", "business"], "parts": [5, 7]},

    {"word": "warranty", "ipa": "/ˈwɒrənti/", "type": "noun",
     "meaning": "giấy bảo hành, bảo đảm",
     "example_en": "The product comes with a two-year warranty.",
     "example_vi": "Sản phẩm đi kèm bảo hành hai năm.",
     "difficulty": 1, "topics": ["business", "logistics"], "parts": [5, 6]},

    {"word": "workforce", "ipa": "/ˈwɜːrkfɔːrs/", "type": "noun",
     "meaning": "lực lượng lao động",
     "example_en": "The company plans to expand its workforce next year.",
     "example_vi": "Công ty dự định mở rộng lực lượng lao động năm tới.",
     "difficulty": 1, "topics": ["hr", "business"], "parts": [5, 7]},
]


# ── Part 5 — Grammar Cloze ────────────────────────────────────────────────────

PART5 = [
    {
        "stem": "The new policy will be _____ to all employees starting next month.",
        "options": ["applying", "applies", "applied", "apply"],
        "correct_index": 2,
        "explanation": "Dùng passive voice 'be applied' vì chủ ngữ (policy) nhận hành động.",
        "grammar_point": "Passive Voice",
        "difficulty": 1, "topic": "hr",
    },
    {
        "stem": "Sales _____ by 15% in the third quarter compared to last year.",
        "options": ["increased", "increasing", "increase", "to increase"],
        "correct_index": 0,
        "explanation": "'Sales increased' — chủ ngữ số nhiều, động từ quá khứ đơn.",
        "grammar_point": "Past Tense",
        "difficulty": 1, "topic": "finance",
    },
    {
        "stem": "The report must be submitted _____ the end of the business day.",
        "options": ["by", "until", "during", "within"],
        "correct_index": 0,
        "explanation": "'By' chỉ thời hạn cuối cùng (deadline). 'Until' chỉ khoảng thời gian liên tục.",
        "grammar_point": "Prepositions of Time",
        "difficulty": 2, "topic": "office",
    },
    {
        "stem": "Employees are _____ to attend the annual safety training.",
        "options": ["requiring", "required", "requirement", "require"],
        "correct_index": 1,
        "explanation": "'be required to' = bắt buộc phải. Dạng passive với be + past participle.",
        "grammar_point": "Passive Voice / Modal",
        "difficulty": 1, "topic": "hr",
    },
    {
        "stem": "The _____ of the new office building was completed ahead of schedule.",
        "options": ["construct", "constructed", "construction", "constructing"],
        "correct_index": 2,
        "explanation": "Sau 'The' cần danh từ. 'Construction' là danh từ (sự xây dựng).",
        "grammar_point": "Parts of Speech (Noun)",
        "difficulty": 1, "topic": "business",
    },
    {
        "stem": "All participants should register _____ advance to secure their seats.",
        "options": ["on", "in", "at", "by"],
        "correct_index": 1,
        "explanation": "'in advance' là cụm cố định nghĩa là 'trước, sớm trước'.",
        "grammar_point": "Fixed Phrases / Collocations",
        "difficulty": 2, "topic": "general",
    },
    {
        "stem": "The manager _____ the budget proposal before the board meeting.",
        "options": ["reviewing", "reviewed", "reviews", "to review"],
        "correct_index": 1,
        "explanation": "Câu hoàn chỉnh cần động từ chia. 'reviewed' — past simple.",
        "grammar_point": "Verb Tenses",
        "difficulty": 1, "topic": "finance",
    },
    {
        "stem": "The conference will be held in Chicago _____ the third week of November.",
        "options": ["at", "in", "during", "along"],
        "correct_index": 2,
        "explanation": "'during' chỉ khoảng thời gian (during a week/month/event).",
        "grammar_point": "Prepositions of Time",
        "difficulty": 2, "topic": "travel",
    },
    {
        "stem": "The research team made _____ progress on the new drug formula.",
        "options": ["consider", "considerable", "considerably", "considered"],
        "correct_index": 1,
        "explanation": "Trước danh từ 'progress' cần tính từ → 'considerable'.",
        "grammar_point": "Parts of Speech (Adjective)",
        "difficulty": 2, "topic": "general",
    },
    {
        "stem": "The contract _____ by both parties before the work can begin.",
        "options": ["signs", "must sign", "must be signed", "signing"],
        "correct_index": 2,
        "explanation": "'must be signed' — thụ động (passive) với modal 'must'.",
        "grammar_point": "Passive with Modal",
        "difficulty": 2, "topic": "business",
    },
    {
        "stem": "Our company has been _____ new software to improve efficiency.",
        "options": ["develop", "developed", "development", "developing"],
        "correct_index": 3,
        "explanation": "'has been developing' — Present Perfect Continuous: hành động đang diễn ra từ quá khứ.",
        "grammar_point": "Present Perfect Continuous",
        "difficulty": 2, "topic": "technology",
    },
    {
        "stem": "The store's _____ hours will change during the holiday season.",
        "options": ["operate", "operational", "operation", "operating"],
        "correct_index": 3,
        "explanation": "'operating hours' — danh từ ghép, 'operating' làm tính ngữ cho 'hours'.",
        "grammar_point": "Compound Nouns / Gerund as Modifier",
        "difficulty": 3, "topic": "office",
    },
    {
        "stem": "Employees who wish to take a leave of absence must submit a request _____ two weeks in advance.",
        "options": ["least", "most", "at least", "at most"],
        "correct_index": 2,
        "explanation": "'at least' = ít nhất. Cụm cố định chỉ số lượng tối thiểu.",
        "grammar_point": "Fixed Phrases",
        "difficulty": 2, "topic": "hr",
    },
    {
        "stem": "Customers are advised to keep their _____ for warranty claims.",
        "options": ["receipts", "received", "receiving", "reception"],
        "correct_index": 0,
        "explanation": "'receipts' = biên lai (danh từ số nhiều) — giữ biên lai để bảo hành.",
        "grammar_point": "Vocabulary in Context",
        "difficulty": 1, "topic": "business",
    },
    {
        "stem": "The conference room _____ when we tried to hold our meeting.",
        "options": ["was occupied", "occupied", "is occupying", "has occupied"],
        "correct_index": 0,
        "explanation": "'was occupied' — thụ động quá khứ. Phòng họp 'bị chiếm dụng'.",
        "grammar_point": "Passive Voice (Past)",
        "difficulty": 2, "topic": "office",
    },
]


# ── Part 6 — Text Completion ──────────────────────────────────────────────────

PART6 = [
    {
        "part": 6,
        "type": "single",
        "title": "Memo: Remote Work Policy Update",
        "texts": [
            """To: All Staff
From: Human Resources Department
Subject: Updated Remote Work Policy

Dear Team,

We are pleased to announce that our remote work policy has been (1)_____ to provide greater flexibility. Starting next month, eligible employees may work from home up to three days per week.

To (2)_____ for remote work, employees must have completed at least one year of service and maintained a satisfactory performance record. All remote workers are expected to be available during core business hours from 9 AM to 3 PM.

Equipment such as laptops and headsets will be (3)_____ by the company. Employees working remotely are responsible for maintaining a suitable home workspace and reliable internet connection.

Please submit your remote work request to your department manager by the end of this month. Approved requests will be (4)_____ in the next payroll cycle.

If you have questions about the policy, please contact HR at hr@company.com.

Best regards,
Human Resources"""
        ],
        "questions": [
            {
                "id": str(uuid.uuid4()),
                "stem": "(1) _____ to provide greater flexibility.",
                "options": ["updated", "updating", "update", "to update"],
                "correct_index": 0,
                "explanation": "'has been updated' — Present Perfect Passive. Chính sách 'đã được cập nhật'.",
            },
            {
                "id": str(uuid.uuid4()),
                "stem": "(2) _____ for remote work, employees must have completed…",
                "options": ["qualify", "qualified", "qualifying", "qualification"],
                "correct_index": 0,
                "explanation": "'To qualify for' = để đủ điều kiện. Dạng nguyên mẫu sau 'To'.",
            },
            {
                "id": str(uuid.uuid4()),
                "stem": "(3) Equipment such as laptops and headsets will be _____ by the company.",
                "options": ["provided", "providing", "provision", "provide"],
                "correct_index": 0,
                "explanation": "'be provided by' — Passive voice: thiết bị 'được cung cấp bởi' công ty.",
            },
            {
                "id": str(uuid.uuid4()),
                "stem": "(4) Approved requests will be _____ in the next payroll cycle.",
                "options": ["effective", "effected", "effective on", "in effect"],
                "correct_index": 3,
                "explanation": "'in effect' = có hiệu lực. Cụm cố định trong văn bản hành chính.",
            },
        ],
        "topic": "hr",
        "difficulty": 2,
        "is_active": True,
    },
    {
        "part": 6,
        "type": "single",
        "title": "Letter: Annual Client Review Meeting",
        "texts": [
            """Dear Mr. Thompson,

On behalf of Sterling Financial Advisors, I would like to invite you to our (1)_____ annual client review meeting, scheduled for October 14th at our downtown office.

During this meeting, we will (2)_____ the performance of your investment portfolio over the past year. We will also discuss market trends and opportunities that may be relevant to your financial goals.

Please arrive at 2:00 PM. The meeting is expected to last approximately 90 minutes. Light (3)_____ will be provided. If you require any accommodations or have dietary restrictions, please notify us in advance.

To confirm your attendance, kindly reply to this email or call us at 555-0192 by October 7th. If you are unable to attend (4)_____, we are happy to arrange an alternative date or a virtual meeting.

We look forward to seeing you.

Sincerely,
Patricia Lowe
Senior Account Manager"""
        ],
        "questions": [
            {
                "id": str(uuid.uuid4()),
                "stem": "(1) …our _____ annual client review meeting…",
                "options": ["upcoming", "upcome", "up-coming", "comes up"],
                "correct_index": 0,
                "explanation": "'upcoming' = sắp tới (tính từ ghép). Đứng trước danh từ làm bổ ngữ.",
            },
            {
                "id": str(uuid.uuid4()),
                "stem": "(2) During this meeting, we will _____ the performance…",
                "options": ["review", "reviewed", "reviewing", "be reviewed"],
                "correct_index": 0,
                "explanation": "'will review' — will + V nguyên mẫu, chủ ngữ là 'we' (chủ động).",
            },
            {
                "id": str(uuid.uuid4()),
                "stem": "(3) Light _____ will be provided.",
                "options": ["refresh", "refreshment", "refreshments", "refreshing"],
                "correct_index": 2,
                "explanation": "'refreshments' = đồ ăn nhẹ, thức uống (số nhiều thường dùng trong thư mời).",
            },
            {
                "id": str(uuid.uuid4()),
                "stem": "(4) If you are unable to attend _____…",
                "options": ["in person", "personally", "in personal", "by person"],
                "correct_index": 0,
                "explanation": "'in person' = trực tiếp. Cụm cố định rất phổ biến trong TOEIC.",
            },
        ],
        "topic": "business",
        "difficulty": 2,
        "is_active": True,
    },
]


# ── Part 7 — Reading Comprehension ───────────────────────────────────────────

PART7 = [
    {
        "part": 7,
        "type": "single",
        "title": "Email: Product Launch Event Invitation",
        "texts": [
            """From: marketing@techvision.com
To: press@mediahub.com
Subject: Invitation – TechVision X200 Launch Event
Date: September 3

Dear Media Representatives,

We are excited to invite you to the official launch of the TechVision X200, our latest flagship laptop designed for creative professionals.

Event Details:
Date: September 20
Time: 10:00 AM – 1:00 PM
Venue: The Grand Hall, Riverside Convention Center, Level 2
Dress Code: Business Casual

The event will feature a live product demonstration, hands-on testing stations, and a Q&A session with our lead engineers. Lunch will be provided following the formal presentation.

To secure your spot, please RSVP by September 15 by replying to this email. Please indicate whether you will require a parking pass (a limited number are available on a first-come, first-served basis).

For further inquiries, contact our PR team at press.relations@techvision.com.

We look forward to your presence.

Warm regards,
Amanda Green
Head of Marketing Communications
TechVision Inc."""
        ],
        "questions": [
            {
                "id": str(uuid.uuid4()),
                "stem": "What is the purpose of this email?",
                "options": [
                    "To request a product review from a journalist",
                    "To invite media representatives to a product launch",
                    "To announce a job opening in the marketing department",
                    "To confirm attendance at a trade fair",
                ],
                "correct_index": 1,
                "explanation": "Email mời 'media representatives' tới sự kiện ra mắt sản phẩm TechVision X200.",
            },
            {
                "id": str(uuid.uuid4()),
                "stem": "By what date must recipients respond to the invitation?",
                "options": ["September 3", "September 15", "September 20", "October 1"],
                "correct_index": 1,
                "explanation": "'please RSVP by September 15' — ngày 15 tháng 9 là hạn cuối xác nhận.",
            },
            {
                "id": str(uuid.uuid4()),
                "stem": "What is stated about parking passes?",
                "options": [
                    "They are free for all attendees",
                    "They must be purchased in advance",
                    "Only a limited number are available",
                    "They are provided automatically",
                ],
                "correct_index": 2,
                "explanation": "'a limited number are available on a first-come, first-served basis' — số lượng có hạn.",
            },
            {
                "id": str(uuid.uuid4()),
                "stem": "What will happen after the formal presentation?",
                "options": [
                    "A hands-on testing session will begin",
                    "Participants will take a factory tour",
                    "Lunch will be served",
                    "Product orders will be taken",
                ],
                "correct_index": 2,
                "explanation": "'Lunch will be provided following the formal presentation' — bữa trưa sau phần trình bày.",
            },
        ],
        "topic": "marketing",
        "difficulty": 1,
        "is_active": True,
    },
    {
        "part": 7,
        "type": "single",
        "title": "Notice: Office Renovation Schedule",
        "texts": [
            """NOTICE TO ALL STAFF
BUILDING SERVICES DEPARTMENT

Subject: Second Floor Office Renovation – Disruption Notice

Please be advised that renovations to the second-floor office space will begin on Monday, October 6 and are expected to continue for three weeks.

During this period:
• The main conference room (Room 204) will be closed. Meetings should be scheduled in the lobby meeting pod or the third-floor boardroom.
• The staircase near Room 210 will be closed for safety reasons. Please use the main staircase or elevators.
• Noise and dust levels may be elevated, particularly between 9 AM and 12 PM. Employees sensitive to dust are encouraged to work from alternate locations during morning hours.
• The refreshment station near the east wing will be temporarily relocated to the ground floor break room.

Work will be conducted by Apex Contractors (license no. AC-2241). If you have concerns about the renovation work, please contact Building Services at ext. 4400.

We apologize for any inconvenience and appreciate your patience.

Building Services Department"""
        ],
        "questions": [
            {
                "id": str(uuid.uuid4()),
                "stem": "How long are the renovations expected to last?",
                "options": ["One week", "Two weeks", "Three weeks", "One month"],
                "correct_index": 2,
                "explanation": "'expected to continue for three weeks' — dự kiến kéo dài ba tuần.",
            },
            {
                "id": str(uuid.uuid4()),
                "stem": "Why is the staircase near Room 210 closed?",
                "options": [
                    "It is being repainted",
                    "It is closed for safety reasons",
                    "It is under routine maintenance",
                    "It leads to a restricted area",
                ],
                "correct_index": 1,
                "explanation": "'closed for safety reasons' — đóng cửa vì lý do an toàn.",
            },
            {
                "id": str(uuid.uuid4()),
                "stem": "What are employees sensitive to dust advised to do?",
                "options": [
                    "Wear protective masks",
                    "Work from home during all three weeks",
                    "Work from alternate locations during morning hours",
                    "Take medical leave",
                ],
                "correct_index": 2,
                "explanation": "'encouraged to work from alternate locations during morning hours' — buổi sáng là thời gian bụi nhiều nhất.",
            },
            {
                "id": str(uuid.uuid4()),
                "stem": "Who should be contacted regarding concerns about the renovation?",
                "options": [
                    "The renovation contractor directly",
                    "Building Services at ext. 4400",
                    "The HR department",
                    "The department manager",
                ],
                "correct_index": 1,
                "explanation": "'contact Building Services at ext. 4400' — liên hệ Bộ phận Dịch vụ Tòa nhà.",
            },
        ],
        "topic": "office",
        "difficulty": 1,
        "is_active": True,
    },
]


# ── Seed Runner ───────────────────────────────────────────────────────────────

def seed_vocab():
    col = db.toeic_vocab
    inserted = 0
    skipped = 0
    for v in VOCAB:
        existing = col.find_one({"word": v["word"].lower()})
        if existing:
            skipped += 1
            continue
        col.insert_one({
            **v,
            "word": v["word"].lower(),
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        })
        inserted += 1
    print(f"  Vocab: {inserted} inserted, {skipped} skipped (already exist)")


def seed_part5():
    col = db.toeic_questions
    inserted = 0
    skipped = 0
    for q in PART5:
        existing = col.find_one({"stem": q["stem"], "part": 5})
        if existing:
            skipped += 1
            continue
        col.insert_one({
            **q,
            "part": 5,
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        })
        inserted += 1
    print(f"  Part 5: {inserted} inserted, {skipped} skipped")


def seed_passages(data, label):
    col = db.toeic_passages
    inserted = 0
    skipped = 0
    for p in data:
        existing = col.find_one({"title": p["title"]})
        if existing:
            skipped += 1
            continue
        col.insert_one({
            **p,
            "created_at": now,
            "updated_at": now,
        })
        inserted += 1
    print(f"  {label}: {inserted} inserted, {skipped} skipped")


def main():
    print("\n=== VocabFlow TOEIC Seed Data ===\n")
    seed_vocab()
    seed_part5()
    seed_passages(PART6, "Part 6")
    seed_passages(PART7, "Part 7")

    # Summary
    print(f"\nDB Summary after seeding:")
    print(f"  toeic_vocab:     {db.toeic_vocab.count_documents({'is_active': True})} active words")
    print(f"  toeic_questions: {db.toeic_questions.count_documents({'is_active': True})} Part 5 questions")
    print(f"  toeic_passages:  {db.toeic_passages.count_documents({'part': 6, 'is_active': True})} Part 6 passages")
    print(f"  toeic_passages:  {db.toeic_passages.count_documents({'part': 7, 'is_active': True})} Part 7 passages")
    print("\n✓ Seeding complete!\n")


if __name__ == "__main__":
    main()
