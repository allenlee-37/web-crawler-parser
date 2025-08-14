# ====== 유틸리티 =======
def remove_empty_values(d: dict) -> dict:
    """빈 값의 키를 삭제합니다
    
    info key는 데이터 정합성 검사에 필요하여 제외
    """
    return {k: v for k, v in d.items() if (k == "info" or v not in (None, "", [], {}, set()))}

def clean_img_size(d: dict) -> dict:
    """이미지 사이즈가 발견되지 않을 경우 key 값에서 삭제합니다.
    """
    if "img_size" in d and d["img_size"] == {"width": None, "height": None}:
        del d["img_size"]
    return d
