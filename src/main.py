import yaml
import json
from pathlib import Path
from .metamodel import KTMeta, CustomKTMeta
from .crawler import KTCrawler, scrape_korean_spelling

def save_to_jsonl(kt_meta, output_dir):
    """KTMeta 객체를 JSONL 형식으로 파일에 저장합니다.
    
    KTMeta 객체의 메타데이터를 딕셔너리로 변환한 후,
    JSON Lines 형식으로 지정된 디렉토리에 저장합니다.
    파일명은 KTMeta.file_path 속성에서 자동으로 생성됩니다.
    
    Args:
        kt_meta (KTMeta): 저장할 메타데이터를 포함한 KTMeta 객체
        output_dir (str): JSONL 파일을 저장할 디렉토리 경로
        
    Note:
        - 파일은 UTF-8 인코딩으로 저장됩니다
        - JSON 출력 시 ensure_ascii=False로 한글 문자를 그대로 유지합니다
        - 기존 파일이 있으면 덮어쓰기됩니다
    """
    # kt_meta가 dict가 아니면 to_dict()로 변환
    data = kt_meta.to_dict() if hasattr(kt_meta, "to_dict") else kt_meta
    save_path = f"{output_dir}/{kt_meta.file_path}"
    with open(save_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(data, ensure_ascii=False) + "\n")


# ====== main 함수 및 실행부 ======
def main():
    src_dir = Path(__file__).parent
    base_dir = src_dir.parent 
    config_dir = base_dir / "config.yaml" 
    with open(config_dir, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    output_dir = base_dir / config['output_dir']
    for idx, (page_name, url) in enumerate(config['url'].items()):
        html_content = scrape_korean_spelling(url=url,output_dir=output_dir)

        kt_meta = CustomKTMeta(
            html_content=html_content,
            data_id=idx+1, # 1부터 시작
            data_source=config['data_source'],
            source_url=url, # 필수 x
            category_main=config['category_main'],
            category_sub=config['category_sub'], # 필수 x
            data_type=[],
            collected_date=config['collected_date'],
            data_author=config['data_author'], # 필수 x
            personal_filtering=False, # 필수 x
            copyright=config['copyright'],
            add_info={},
            output_dir=output_dir,
            page_name=page_name,
            )
        # print(kt_meta)

        save_to_jsonl(kt_meta, output_dir)
        # break


if __name__ == "__main__":
    main()
