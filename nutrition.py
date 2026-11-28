"""Gợi ý dinh dưỡng để người trồng tham khảo theo giai đoạn của cây cà chua."""

UC_SEEDLINGS = "https://ucanr.edu/sites/default/files/2018-03/280380.pdf"
UMN_TOMATOES = "https://extension.umn.edu/vegetables/growing-tomatoes"
UMN_DISORDERS = "https://extension.umn.edu/plant-diseases/tomato-disorders"
UF_HYDROPONICS = "https://edis.ifas.ufl.edu/publication/CV216/pdf"

STAGES = {
    "seedling": (
        "Cây con",
        "Khi cây ra lá mới, bạn có thể đối chiếu sức phát triển của tán với lượng "
        "đạm đã cung cấp, kể cả đạm từ phân lót nếu có. Nếu cây còn trong khay ươm, "
        "thành phần dinh dưỡng có sẵn trong giá thể cũng là thông tin hữu ích.",
        (UC_SEEDLINGS, UMN_TOMATOES),
    ),
    "vegetative": (
        "Phát triển thân lá",
        "Bạn có thể đối chiếu tốc độ ra lá thật với lượng đạm đã bón và dinh dưỡng "
        "sẵn có trong đất hoặc giá thể. Nếu tán đã xanh rậm, hãy cân nhắc lượng đạm "
        "đang dùng trước khi nghĩ tới việc bón thêm.",
        (UMN_TOMATOES,),
    ),
    "flowering": (
        "Hoa đang nở",
        "Ở giai đoạn ra hoa, bạn có thể theo dõi số hoa đậu quả trên các chùm đầu. "
        "Nếu tán lá phát triển mạnh mà cây đậu ít quả, lượng đạm đã cung cấp "
        "là một yếu tố đáng xem lại.",
        (UMN_TOMATOES, UF_HYDROPONICS),
    ),
    "fruiting": (
        "Quả trên cây",
        "Khi quả đang lớn, bạn có thể đối chiếu lượng đạm và kali cây đang nhận "
        "với số chùm đang mang quả. Nếu quả non bị thối đáy, độ ẩm vùng rễ, "
        "tình trạng rễ và nguồn canxi là những yếu tố đáng xem xét cùng nhau.",
        (UF_HYDROPONICS, UMN_TOMATOES, UMN_DISORDERS),
    ),
}

SYSTEM_CHECKS = {
    "soil": (
        "Với cây trồng trên đất, bạn có thể tham khảo kết quả xét nghiệm pH, "
        "lân và kali dễ tiêu, cùng với lượng phân đã bón ở vườn.",
        (UMN_TOMATOES,),
    ),
    "hydroponic": (
        "Với thủy canh hoặc giá thể trơ, bạn có thể so sánh pH và độ dẫn điện "
        "(EC) của dung dịch cấp với dung dịch vùng rễ, rồi đối chiếu với "
        "thành phần nước nguồn và công thức đang dùng.",
        (UF_HYDROPONICS,),
    ),
    None: (
        "Nếu trồng trên đất, bạn có thể tham khảo kết quả xét nghiệm đất và "
        "lượng phân đã bón. Nếu trồng thủy canh, thông tin hữu ích gồm pH, "
        "độ dẫn điện (EC), thành phần nước nguồn và công thức dung dịch đang dùng.",
        (UMN_TOMATOES, UF_HYDROPONICS),
    ),
}


def get_nutrition(stage, system=None):
    """Trả dict JSON với status, stage_vi, advice, checks, sources.

    stage là khóa trong STAGES. Truyền None khi dự đoán chưa chắc chắn.
    system nhận "soil", "hydroponic" hoặc None khi chưa rõ hệ trồng.
    """
    if system not in SYSTEM_CHECKS:
        raise ValueError("system phải là 'soil', 'hydroponic' hoặc None")
    if stage not in STAGES:
        return {
            "status": "needs_review",
            "stage_vi": "Chưa xác định",
            "advice": "Chưa đủ thông tin để gợi ý dinh dưỡng theo giai đoạn.",
            "checks": "Bạn có thể chọn dấu hiệu đã quan sát tại vườn, hoặc chụp lại cây cho rõ lá, hoa hoặc chùm quả.",
            "sources": [],
        }
    stage_vi, advice, stage_sources = STAGES[stage]
    checks, system_sources = SYSTEM_CHECKS[system]
    return {
        "status": "qualitative_guidance",
        "stage_vi": stage_vi,
        "advice": advice,
        "checks": checks,
        "sources": list(dict.fromkeys(stage_sources + system_sources)),
    }
