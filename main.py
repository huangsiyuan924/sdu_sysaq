import requests
import time
import hashlib
import random



token = 
T = "c640ca392cd45fb3a55b00a63a86c618"

APP_KEY = "8fceb735082b5a529312040b58ea780b"

# 基础 URL
BASE_URL = 'https://sysaq.sdu.edu.cn/cg-exam-server'

BASE_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36',
    'accept': 'application/json, text/plain, */*',
    'referer': 'https://sysaq.sdu.edu.cn/lab-study-front/coursePlayer?periodId=4&examId=413',
    'origin': 'https://sysaq.sdu.edu.cn',
    'cookie': 'ISCHECKURLRISK=false; JSESSIONID=8C0A98D3A784DF2E9B62467A1B5D9F2A',
    'cgauthorization': token,
}

# 请求头的sign
def generate_sign(timestamp_e, path_n, payload_a, salt_T):


    # var t = T + n;
    t = salt_T + path_n

    # if ("object" == Object(o["a"])(a))
    if isinstance(payload_a, dict):
        # var c = Object.keys(a).sort()
        sorted_keys = sorted(payload_a.keys())

        # for (var r = 0, i = c.length; r < i; r++)
        for l in sorted_keys:
            d = payload_a[l]
            # "object" != Object(o["a"])(d) && "" !== d && null !== d && void 0 !== d
            if d is not None and d != "" and not isinstance(d, (dict, list)):
                # t += l + d
                t += str(l) + str(d)  # 确保 key 和 value 都转为字符串

    # t += e + " " + T
    t += str(timestamp_e) + " " + salt_T

    # s.a.MD5(t).toString()
    md5_hash = hashlib.md5(t.encode('utf-8')).hexdigest()
    return md5_hash


def process_single_id(session, study_id, duration_seconds):
    """
    这个函数会为单个 study_id 循环提交 POST 请求，
    持续指定的秒数，然后自动退出。
    """
    post_api_path = f"/api/study_upload/{study_id}"
    print(f"[串行任务启动]: 开始为 studyId {study_id} 循环提交 POST 请求 (持续 {duration_seconds} 秒)...")

    start_time = time.time()

    while (time.time() - start_time) < duration_seconds:
        try:
            current_timestamp_ms = int(time.time() * 1000)

            upd = current_timestamp_ms + random.randint(100, 1000)
            payload_data = {
                'uploadTime': upd
            }

            # 为 POST 请求生成签名
            sign = generate_sign(current_timestamp_ms, post_api_path, payload_data, T)

            # 准备 POST 请求头
            post_headers = {
                **BASE_HEADERS,
                'content-type': 'application/x-www-form-urlencoded',
                'app-key': APP_KEY,
                'timestamp': str(current_timestamp_ms),
                'sign': sign,
            }

            response = session.post(
                BASE_URL + post_api_path,
                headers=post_headers,
                data=payload_data
            )

            response_text = response.text
            print(f"[{study_id}]: POST 响应: {response.status_code} - {response_text[:50]}...")

        except requests.exceptions.RequestException as e:
            print(f"[{study_id}]: POST 请求失败: {e}")
        except Exception as e:
            print(f"[{study_id}]: 发生未知错误: {e}")

        # (如果 duration 是 20 秒，则会执行 2 次)
        time.sleep(10)

    print(f"[串行任务结束]: studyId {study_id} 的 {duration_seconds} 秒任务已完成。")


def main():
    with requests.Session() as session:

        print("--- 阶段 1: 开始通过 API 爬取未完成的任务列表... ---")
        tasks_to_run = []  # 存放需要运行的任务

        for page_num in range(0, 10):
            print(f"  正在获取第 {page_num + 1}/10 页的任务...")
            get_api_path = "/api/page_study_content"
            get_timestamp = int(time.time() * 1000)

            # (新) 这是 GET 请求的 URL 查询参数
            get_params = {
                'examId': 413,
                'type': 1,
                'page': page_num,
                'size': 15,
                'nocache': get_timestamp
            }

            get_sign = generate_sign(get_timestamp, get_api_path, get_params, T)

            get_headers = {
                **BASE_HEADERS,
                'app-key': APP_KEY,
                'timestamp': str(get_timestamp),
                'sign': get_sign,
                'content-type': 'application/json;charset=UTF-8',
            }

            try:
                response = session.get(
                    BASE_URL + get_api_path,
                    headers=get_headers,
                    params=get_params
                )

                if response.status_code == 200:
                    data = response.json()

                    if data.get('code') != 200:
                        print(
                            f"  [失败] {get_api_path} (Page: {page_num}) -> 业务逻辑失败 (Code: {data.get('code')}): {data.get('message')}")
                        continue  # 跳过此页

                    data_content = data.get('data')
                    if not data_content:
                        print(f"  [提示] {get_api_path} (Page: {page_num}) -> 'data' 字段为空。")
                        continue

                    content_list = data_content.get('content', [])
                    if not content_list:
                        print(f"  [提示] 这一页 (Page: {page_num}) 没有内容。")

                    for item in content_list:
                        study_length = item.get('studyLength', 0)
                        require_study_length = item.get('requireStudyLength', 0)

                        if study_length < require_study_length:
                            table_code = item.get('tableCode')
                            item_id = item.get('id')
                            title = item.get('title')

                            remaining_seconds = require_study_length - study_length
                            duration_to_run = remaining_seconds + 10  # 剩余秒数 + 10 秒

                            tasks_to_run.append({
                                'table_code': table_code,
                                'item_id': item_id,
                                'duration': duration_to_run,
                                'title': title
                            })
                            print(f"  [任务添加] '{title}' (未完成: {study_length}/{require_study_length})")

                    if data_content.get('last', False):
                        print("  [提示] 已是最后一页，停止翻页。")
                        break
                else:
                    print(f"  [失败] 获取任务列表失败 -> 状态码: {response.status_code}, 响应: {response.text[:50]}...")

            except requests.exceptions.RequestException as e:
                print(f"  [错误] 获取任务列表网络请求失败: {e}")

            time.sleep(0.5)

        if not tasks_to_run:
            print("--- 阶段 1 完成: 未找到任何需要处理的任务，脚本退出 ---")
            return

        print(f"\n--- 阶段 1 完成: 共找到 {len(tasks_to_run)} 个未完成的任务 ---")

        print(f"\n--- 阶段 2: 正在为 {len(tasks_to_run)} 个任务启动串行处理... ---")

        for task in tasks_to_run:
            i = task['table_code']
            j = task['item_id']
            duration = task['duration']
            title = task['title']

            print(f"\n--- 正在处理任务: '{title}' ({i}/{j}) ---")

            if i == 10:
                get_studyid_path = f"/api/video_study/{j}"
            else:
                get_studyid_path = f"/api/study/{i}/{j}"
            print(get_studyid_path)
            try:
                get_timestamp = int(time.time() * 1000)
                get_payload = {
                    'beginTime': get_timestamp + 76,
                    'examId': 413
                }
                get_sign = generate_sign(get_timestamp, get_studyid_path, get_payload, T)
                get_headers = {
                    **BASE_HEADERS,
                    'app-key': APP_KEY,
                    'timestamp': str(get_timestamp),
                    'sign': get_sign,
                    'content-type': 'application/x-www-form-urlencoded',
                }

                response = session.post(BASE_URL + get_studyid_path, headers=get_headers, data=get_payload)

                if response.status_code == 200:
                    data = response.json()

                    if data.get('code') != 200:
                        print(
                            f"  [失败] {get_studyid_path} -> 业务逻辑失败 (Code: {data.get('code')}): {data.get('message')}")
                        continue  # 跳过此任务

                    data_content = data.get('data')
                    if not data_content:
                        print(f"  [提示] {get_studyid_path} -> 'data' 字段为空。")
                        continue

                    study_id = data_content.get('studyId')

                    if study_id:
                        print(f"  [成功] 获取到 studyId: {study_id}")
                        # --- 步骤 2b: 使用动态时长调用 worker ---
                        process_single_id(session, study_id, duration)
                    else:
                        print(
                            f"  [提示] {get_studyid_path} -> 响应正常, 但未找到 studyId (消息: {data.get('message')})")
                else:
                    print(
                        f"  [失败] {get_studyid_path} -> 无法获取 studyId, 状态码: {response.status_code}, 响应: {response.text[:50]}...")

            except requests.exceptions.JSONDecodeError:
                print(f"  [错误] {get_studyid_path} -> 无法解析 JSON 响应: {response.text[:50]}...")
            except requests.exceptions.RequestException as e:
                print(f"  [错误] {get_studyid_path} -> 网络请求失败: {e}")

            print(f"--- 任务 '{title}' ({i}/{j}) 处理完毕，准备处理下一个... ---")
            time.sleep(1)  # 每个大任务之间暂停 1 秒

        print(f"\n--- 阶段 2 完成: 所有 {len(tasks_to_run)} 个任务均已处理完毕。脚本退出。 ---")


if __name__ == "__main__":
    main()

