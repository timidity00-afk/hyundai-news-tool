# 현대자동차그룹 뉴스 (모바일 웹앱) - 설정 순서

다른 앱과 별개로 **새 저장소**(예: hyundai-news-tool)를 만들어 올리세요. 인증키는 필요 없습니다.

1. GitHub에서 공개(Public) 저장소를 새로 만듭니다. (README 등 체크 항목은 모두 비움)
2. 이 폴더의 파일 전부(workflow-update.yml 포함)를 Upload files로 올립니다.
3. Settings > Pages: Branch `main` / `(root)` 저장.
4. 저장소에서 workflow-update.yml을 열고 연필 아이콘(Edit)을 눌러, 파일 이름 맨 앞에 `.github/workflows/`를 입력한 뒤 Commit합니다. 첫 수집이 자동 실행됩니다.
5. Actions 탭에서 update-data가 초록 체크가 되면 완료. 주소: https://계정이름.github.io/저장소이름/

- 검색어, 기간, 제외할 단어, 계열사 표시는 `fetch_data.py` 위쪽에서 바꿉니다.
- 이미 운영 중일 때는 고칠 파일만 올리고 data.json은 다시 올리지 마세요(샘플로 덮어써짐).
