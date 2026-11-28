# 과제2 · 에이전트와 함께 만드는 URL 단축기

2026-2 **고급알고리즘**(SIT2001-01) 과제2의 **시작 저장소**입니다.
채팅창에 묻고 복사·붙여넣기 하던 방식에서 벗어나, Codespace 안의 에이전트가
저장소를 읽고, 파일을 고치고, 테스트를 직접 돌리게 하는 방법을 익힙니다.

- 과제 안내: [lec-algorithm.github.io/lecture/article/hw2-2026](https://lec-algorithm.github.io/lecture/article/hw2-2026/)
- 수업 슬라이드: [lec-algorithm.github.io/lecture/slides/hw2-2026](https://lec-algorithm.github.io/lecture/slides/hw2-2026/)
- 해시 테이블 복습: [주제 08 해시 테이블](https://lec-algorithm.github.io/lecture/course/topic-08-hashing/)

## 시작하기

1. 이 저장소 상단의 **Use this template** → **Create a new repository**
2. 저장소 이름은 `algorithms-hw2`처럼 정합니다. 공개(Public)로 만듭니다.
3. 만들어진 **내 저장소**에서 **Code** → **Codespaces** 탭 → **Create codespace on main**
4. 왼쪽 막대의 Copilot 아이콘을 눌러 채팅 창을 열고, 창 아래쪽에서 **Agent** 모드를 고릅니다.

## 들어 있는 것

| 파일 | 하는 일 |
| --- | --- |
| `SPEC.md` | 명세 틀. 에이전트가 초안을 쓰고 **본인이 고칩니다** |
| `src/` · `tests/` · `experiments/` | 비어 있습니다. 수업에서 채웁니다 |
| `tools/catchup.sh` | 수업 중 놓친 단계를 따라잡는 스크립트 |
| `Makefile` | `make test` · `make serve` · `make experiment` · `make experiment-compare` |

정답 코드는 들어 있지 않습니다. 에이전트는 작업 공간의 파일을 읽으므로, 정답이
옆에 있으면 그대로 베껴 와서 연습이 되지 않습니다.

## 명령

컨테이너 안(Codespaces 터미널)에서 실행합니다.

| 하고 싶은 것 | 명령 |
| --- | --- |
| 테스트 | `make test` |
| 웹 서버 (포트 8000) | `make serve` |
| 체이닝 적재율 실험 | `make experiment` |
| 체이닝·선형 탐지 비교 | `make experiment-compare` |
| 놓친 단계 따라잡기 | `sh tools/catchup.sh <단계 번호>` |

외부 라이브러리는 쓰지 않습니다. Python 표준 모듈만으로 충분합니다.

## 웹 서버

`make serve`는 `0.0.0.0:8000`에서 웹 서버를 실행합니다. Codespaces에서는
포트 8000을 전달해 브라우저로 접속할 수 있습니다. 다른 포트를 사용하려면
`PORT=8080 make serve`처럼 지정합니다.

기본 저장 방식은 체이닝입니다. 선형 탐지를 사용하려면
`make serve TABLE_TYPE=linear`로 실행합니다. 체이닝을 명시하려면
`make serve TABLE_TYPE=chaining`을 사용합니다. 두 방식 모두 `HOST`와
`PORT` 설정을 지원합니다.

## 적재율 실험

`make experiment`는 초기 용량 4,093, 자동 확장 없음으로 실제 체이닝
`HashTable`을 측정합니다. 고정 난수 시드로 생성한 URL을 적재율 0.25, 0.5,
1, 2, 3, 4까지 저장하고, 성공·실패 탐색에서 비교한 연결 리스트 노드 수의
평균을 이론값과 비교합니다. 결과는 `experiments/results.csv`와
`experiments/results.svg`에 기록됩니다.

`make experiment-compare`는 용량 4,093, 자동 확장 없음으로 실제
`HashTable`과 `LinearHashTable`을 비교합니다. 난수 시드 `20261128`을 사용하고,
목표 적재율 0.1~0.9 각각에서 항목 수만큼의 성공 URL과 같은 수의 미등록 URL을
생성합니다. 같은 URL과 삽입 순서, 성공·실패 조회 목록을 두 테이블에 적용합니다.
성공·실패 조회를 따로 측정하며, 체이닝은 비교한 연결 노드 수, 선형 탐지는
확인한 슬롯 수의 평균을 기록합니다. 선형 탐지의 실패 횟수에는 종료를 결정한
마지막 빈 슬롯이 포함됩니다. 삽입·재해시 비용은 조회 측정에 포함하지 않습니다.
이론값은 실제 적재율(항목 수/용량)로 계산하며, 기존 체이닝 결과를 덮어쓰지 않고
`experiments/comparison.csv`와 `experiments/comparison.svg`에 저장합니다.

## 로컬에서 하기

```sh
git clone https://github.com/<본인 계정>/<내 저장소>.git
cd <내 저장소>
docker compose up -d
docker compose exec lab bash
```

**이후 모든 `docker compose` 명령은 이 폴더에서 칩니다.**
