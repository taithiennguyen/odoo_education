import json
import logging
import time

from odoo import models, _
from odoo.exceptions import AccessError, UserError

_logger = logging.getLogger(__name__)


CLAUDE_CODE_TOOLS = [
    {
        "name": "list_odoo_modules",
        "description": (
            "Liệt kê các module Odoo và OpenEduCat "
            "có trong những thư mục mã nguồn được phép. "
            "Trả về tên module, phiên bản và dependencies."
        ),
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
            "additionalProperties": False,
        },
    },
    {
        "name": "list_module_files",
        "description": (
            "Liệt kê các file bên trong một module Odoo. "
            "Dùng công cụ này để tìm file Python hoặc XML "
            "trước khi yêu cầu đọc nội dung."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "module_name": {
                    "type": "string",
                    "description": (
                        "Tên kỹ thuật của module, "
                        "ví dụ openeducat_fees."
                    ),
                },
            },
            "required": ["module_name"],
            "additionalProperties": False,
        },
    },
    {
        "name": "read_module_file",
        "description": (
            "Đọc nội dung một file Python, XML hoặc SCSS"
            "thuộc module Odoo được phép. "
            "Chỉ đọc, không chỉnh sửa file."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "module_name": {
                    "type": "string",
                    "description": "Tên kỹ thuật của module.",
                },
                "file_path": {
                    "type": "string",
                    "description": (
                        "Đường dẫn tương đối bên trong module, "
                        "ví dụ models/student.py."
                    ),
                },
            },
            "required": ["module_name", "file_path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "analyze_odoo_module",
        "description": (
            "Phân tích cấu trúc tổng quan của một module Odoo được phép. "
            "Trả về metadata manifest, dependencies, số lượng file theo "
            "đuôi và nhóm thư mục như models, views, security, wizard, "
            "report, controllers và static. Chỉ đọc mã nguồn, không sửa file. "
            "Nếu truncated là true, danh sách file chưa đầy đủ."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "module_name": {
                    "type": "string",
                    "description": "Tên kỹ thuật của module, ví dụ openeducat_fees.",
                },
            },
            "required": ["module_name"],
            "additionalProperties": False,
        },
    },
        {
        "name": "generate_patch",
        "description": (
            "Tạo một Draft Patch đề xuất thay đổi mã nguồn cho "
            "Change Request đã tồn tại. Chỉ tạo bản ghi đề xuất, "
            "không chỉnh sửa file nguồn, không phê duyệt và không Apply. "
            "Chỉ hỗ trợ module erp_claude_developer và các file "
            "được Patch Policy cho phép. "
            "patch_content phải là Unified Diff hợp lệ, "
            "chỉ thay đổi một file và khớp chính xác nội dung nguồn. "
            "Phải có change_request_id hợp lệ do người dùng cung cấp. "
            "Không tự suy đoán ID."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "change_request_id": {
                    "type": "integer",
                    "minimum": 1,
                    "description": (
                        "ID Change Request đã tồn tại, "
                        "được người dùng cung cấp."
                    ),
                },
                "patch_content": {
                    "type": "string",
                    "description": (
                        "Nội dung Unified Diff hoàn chỉnh "
                        "cho đúng một file."
                    ),
                },
            },
            "required": [
                "change_request_id",
                "patch_content",
            ],
            "additionalProperties": False,
        },
    },
]


class ClaudeDeveloperDashboard(models.Model):
    _inherit = "claude.developer.dashboard"

    def _execute_claude_code_tool(self, tool_name, tool_input):
        self.ensure_one()

        # Kiểm tra quyền trước khi thực hiện bất kỳ công cụ nào.
        self._check_code_reader_access()
        _logger.info(
            "CLAUDE TOOL EXECUTED | dashboard_id=%s | tool=%s",
            self.id,
            tool_name,
        )

        if not isinstance(tool_input, dict):
            raise UserError(
                _("Dữ liệu đầu vào công cụ không hợp lệ.")
            )

        # Chỉ cho phép bốn công cụ đọc và phân tích mã nguồn đã khai báo.
        if tool_name == "list_odoo_modules":
            if tool_input:
                raise UserError(
                    _("Công cụ liệt kê module không nhận tham số.")
                )

            result = self.action_list_odoo_modules()

        elif tool_name == "list_module_files":
            if set(tool_input) != {"module_name"}:
                raise UserError(
                    _("Tham số công cụ liệt kê file không hợp lệ.")
                )

            result = self.action_list_module_files(
                tool_input["module_name"]
            )

        elif tool_name == "read_module_file":
            if set(tool_input) != {
                "module_name",
                "file_path",
            }:
                raise UserError(
                    _("Tham số công cụ đọc file không hợp lệ.")
                )

            result = self.action_read_module_file(
                tool_input["module_name"],
                tool_input["file_path"],
            )

        elif tool_name == "analyze_odoo_module":
            if set(tool_input) != {"module_name"}:
                raise UserError(
                    _("Tham số công cụ phân tích module không hợp lệ.")
                )

            result = self.action_analyze_odoo_module(
                tool_input["module_name"]
            )

        elif tool_name == "generate_patch":
            # Chỉ quản trị viên được tạo Draft Patch.
            if not self.env.user.has_group("base.group_system"):
                raise AccessError(
                    _("Chỉ quản trị viên được tạo Draft Patch.")
                )

            if set(tool_input) != {
                "change_request_id",
                "patch_content",
            }:
                raise UserError(
                    _("Tham số generate_patch không hợp lệ.")
                )

            cr_id = tool_input["change_request_id"]
            patch_content = tool_input["patch_content"]

            if type(cr_id) is not int or cr_id <= 0:
                raise UserError(
                    _("Change Request ID không hợp lệ.")
                )

            if (
                not isinstance(patch_content, str)
                or not patch_content.strip()
                or len(patch_content.encode("utf-8")) > 262144
            ):
                raise UserError(
                    _("Nội dung Patch không hợp lệ hoặc quá lớn.")
                )

            change_request = self.env[
                "claude.developer.change.request"
            ].browse(cr_id).exists()

            if not change_request:
                raise UserError(
                    _("Change Request không tồn tại.")
                )

            # Không cho Claude tự chuyển trạng thái phê duyệt.
            if change_request.state != "draft":
                raise UserError(
                    _("Chỉ được tạo Patch cho Change Request ở trạng thái Draft.")
                )

            # Quyền sở hữu và chính sách file tiếp tục được
            # kiểm tra trong _create_generated_patch().
            patch = self.env[
                "claude.developer.patch"
            ]._create_generated_patch(
                change_request,
                patch_content,
            )

            result = {
                "status": "draft_created",
                "patch_id": patch.id,
                "change_request_id": change_request.id,
                "message": (
                    "Đã tạo Draft Patch. "
                    "Chưa phê duyệt và chưa chỉnh sửa file nguồn."
                ),
            }

        else:
            raise UserError(
                _("Claude yêu cầu công cụ không được phép.")
            )

        return json.dumps(
            result,
            ensure_ascii=False,
        )


    def action_ask_claude(self):
        self.ensure_one()

        if self.user_id and self.user_id != self.env.user:
            raise UserError(_("Bạn không phải chủ sở hữu cuộc trò chuyện."))

        params = self.env["ir.config_parameter"].sudo()
        api_key = params.get_param("erp_claude_developer.api_key")
        model_id = params.get_param("erp_claude_developer.model")
        if not api_key:
            raise UserError(_("Chưa cấu hình Claude API Key."))
        if not model_id:
            raise UserError(_("Chưa cấu hình Claude Model ID."))

        try:
            from anthropic import Anthropic
        except ImportError:
            raise UserError(_("Chưa cài thư viện Python anthropic."))

        message_model = self.env["claude.developer.message"]
        messages = message_model.search(
            [
                ("dashboard_id", "=", self.id),
                ("role", "in", ["user", "assistant"]),
            ],
            order="id desc",
            limit=20,
        ).sorted("id")

        # Lượt mới dùng transcript đầy đủ; các lượt cũ dùng tool_history.
        api_messages = []
        for msg in messages:
            if not msg.content:
                continue

            stored = msg.api_content if msg.role == "assistant" else None
            if isinstance(stored, dict) and isinstance(stored.get("turn_messages"), list):
                # turn_messages gồm các message sau câu hỏi user của lượt đó.
                for item in stored["turn_messages"]:
                    if (
                        isinstance(item, dict)
                        and item.get("role") in ("assistant", "user")
                        and isinstance(item.get("content"), (list, str))
                    ):
                        api_messages.append({"role": item["role"], "content": item["content"]})
                continue

            # Tương thích dữ liệu trước Bước 15, không sửa bản ghi cũ.
            if isinstance(stored, dict) and isinstance(stored.get("tool_history"), list):
                for item in stored["tool_history"]:
                    if (
                        isinstance(item, dict)
                        and item.get("role") in ("assistant", "user")
                        and isinstance(item.get("content"), list)
                    ):
                        api_messages.append({"role": item["role"], "content": item["content"]})

            if (
                api_messages
                and api_messages[-1]["role"] == msg.role
                and isinstance(api_messages[-1]["content"], str)
            ):
                api_messages[-1]["content"] += "\n\n" + msg.content
            else:
                api_messages.append({"role": msg.role, "content": msg.content})

        if not api_messages:
            raise UserError(_("Chưa có tin nhắn để gửi Claude."))
        if api_messages[-1]["role"] != "user":
            raise UserError(_("Tin nhắn cuối phải là của người dùng."))

        try:
            client = Anthropic(api_key=api_key, timeout=60.0, max_retries=0)
            start_time = time.perf_counter()
            max_tool_rounds = 5
            max_tool_calls = 12
            tool_calls = 0
            max_text_continuations = 3
            answer = None

            conversation = list(api_messages)
            # Transcript của lượt hiện tại, giữ nguyên thứ tự các thông điệp.
            turn_messages = []
            system_prompt = (
                "Bạn là Claude AI Developer, trợ lý lập trình Odoo 19. "
                "Hỗ trợ phân tích Python, XML, JavaScript, OWL và PostgreSQL. "
                "Ưu tiên trả lời bằng tiếng Việt. "
                "Bạn có công cụ đọc, phân tích mã nguồn Odoo/OpenEduCat "
                "và công cụ generate_patch để đề xuất thay đổi. "
                "generate_patch chỉ tạo Draft Patch trong cơ sở dữ liệu, "
                "không sửa file nguồn, không phê duyệt và không Apply. "
                "Chỉ gọi generate_patch khi người dùng yêu cầu tạo Patch "
                "và cung cấp Change Request ID hợp lệ. "
                "Không tự suy đoán Change Request ID. "
                "Khi cần thông tin về mã nguồn thực tế, hãy dùng công cụ thay vì suy đoán. "
                "Không tự ý thay đổi hệ thống. "
                "Lịch sử tool_use/tool_result có thể được cung cấp trong hội thoại. "
                "Chỉ khẳng định đã gọi công cụ khi có tool_use/tool_result tương ứng; "
                "không tự suy đoán hoặc tự phủ nhận các lần gọi công cụ trước đó."
            )

            for tool_round in range(max_tool_rounds + 1):
                tool_choice = (
                    {"type": "none"}
                    if tool_round == max_tool_rounds
                    else {"type": "auto"}
                )
                response = client.messages.create(
                    model=model_id,
                    max_tokens=2048,
                    system=system_prompt,
                    tools=CLAUDE_CODE_TOOLS,
                    tool_choice=tool_choice,
                    messages=conversation,
                )

                tool_blocks = [
                    block for block in response.content if block.type == "tool_use"
                ]
                if response.stop_reason == "max_tokens" and tool_blocks:
                    # Một tool_use có thể chưa hoàn chỉnh; tuyệt đối không chạy.
                    raise UserError(_(
                        "Claude bị ngắt khi tạo lời gọi công cụ. "
                        "Không thực thi công cụ chưa hoàn chỉnh. "
                        "Hãy thử yêu cầu ngắn hơn."
                    ))

                if not tool_blocks:
                    text_parts = []
                    continuation_count = 0
                    while True:
                        blocks = [
                            block.model_dump(exclude_none=True)
                            for block in response.content
                        ]
                        text_parts.extend(
                            block.text for block in response.content
                            if block.type == "text"
                        )
                        if not blocks:
                            raise UserError(_("Claude không trả về nội dung hợp lệ."))

                        assistant_part = {"role": "assistant", "content": blocks}
                        turn_messages.append(assistant_part)

                        if response.stop_reason != "max_tokens":
                            break
                        if continuation_count >= max_text_continuations:
                            break

                        continuation_count += 1
                        conversation.append(assistant_part)
                        continue_prompt = {
                            "role": "user",
                            "content": (
                                "Tiếp tục câu trả lời đang dở từ vị trí vừa dừng. "
                                "Không lặp lại phần đã viết. Không gọi công cụ."
                            ),
                        }
                        conversation.append(continue_prompt)
                        turn_messages.append(continue_prompt)

                        response = client.messages.create(
                            model=model_id,
                            max_tokens=2048,
                            system=system_prompt,
                            tools=CLAUDE_CODE_TOOLS,
                            tool_choice={"type": "none"},
                            messages=conversation,
                        )
                        if any(block.type == "tool_use" for block in response.content):
                            raise UserError(_(
                                "Claude trả về lời gọi công cụ không mong đợi "
                                "trong quá trình tiếp tục văn bản."
                            ))

                    answer = "\n".join(part for part in text_parts if part).strip()
                    if response.stop_reason == "max_tokens":
                        answer += (
                            "\n\n[Thông báo: Câu trả lời đã đạt giới hạn "
                            "số lần tiếp tục và có thể chưa hoàn chỉnh.]"
                        )
                    break

                # Bảo toàn ID, thứ tự và nội dung của từng lời gọi công cụ.
                assistant_tool_message = {
                    "role": "assistant",
                    "content": [block.model_dump(exclude_none=True) for block in response.content],
                }
                conversation.append(assistant_tool_message)
                turn_messages.append(assistant_tool_message)

                tool_results = []
                for block in tool_blocks:
                    tool_calls += 1
                    if tool_calls > max_tool_calls:
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": "Đã đạt giới hạn số lần gọi công cụ.",
                            "is_error": True,
                        })
                        continue
                    try:
                        tool_output = self._execute_claude_code_tool(
                            block.name, block.input
                        )
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": tool_output,
                        })
                    except (UserError, AccessError) as error:
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": str(error),
                            "is_error": True,
                        })

                user_tool_message = {"role": "user", "content": tool_results}
                conversation.append(user_tool_message)
                turn_messages.append(user_tool_message)

            elapsed = time.perf_counter() - start_time
            _logger.info(
                "CLAUDE API TIMING | dashboard_id=%s | model=%s | elapsed=%.2f seconds",
                self.id, model_id, elapsed,
            )
            if not answer:
                raise UserError(_("Claude không trả về nội dung văn bản."))

            # Một bản ghi assistant chứa câu trả lời hiển thị và transcript
            # công cụ của lượt đó. Tin nhắn cũ không cần di chuyển dữ liệu.
            assistant_message = message_model.create({
                "dashboard_id": self.id,
                "role": "assistant",
                "content": answer,
                "api_content": {"turn_messages": turn_messages},
            })
            self.write({"last_message_date": assistant_message.create_date})
            return {
                "id": assistant_message.id,
                "role": "assistant",
                "content": answer,
            }

        except (UserError, AccessError):
            raise
        except Exception as error:
            _logger.exception("Claude API request failed for dashboard %s", self.id)
            raise UserError(
                _(
                    "Không thể kết nối Claude API. "
                    "Vui lòng kiểm tra Model ID, tín dụng API và nhật ký Odoo."
                )
            ) from error
