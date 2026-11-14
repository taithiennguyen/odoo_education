
/** @odoo-module **/

import { Component, useState, onWillStart } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { user } from "@web/core/user";
import { ConfirmationDialog } from "@web/core/confirmation_dialog/confirmation_dialog";

export class ClaudeChat extends Component {
    static template = "erp_claude_developer.ClaudeChat";

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.dialog = useService("dialog");
        this.user = user;

        this.state = useState({
            message: "",
            messages: [],
            conversations: [],
            dashboardId: null,
            sending: false,
            loading: false,
            deleting: false,
        });

        // Tránh dữ liệu tải cũ ghi đè chat đang mở
        this.loadSequence = 0;

        onWillStart(async () => {
            await this.loadConversations();
        });
    }

    // ==========================================
    // 1. TẢI DANH SÁCH CUỘC TRÒ CHUYỆN
    // ==========================================

    async fetchConversations() {
        return await this.orm.searchRead(
            "claude.developer.dashboard",
            [
                ["user_id", "=", this.user.userId],
            ],
            ["id", "name", "last_message_date"],
            {
                order: "last_message_date desc, id desc",
            }
        );
    }

    async refreshConversations() {
        this.state.conversations =
            await this.fetchConversations();
    }

    async loadConversations() {
        try {
            await this.refreshConversations();

            if (this.state.conversations.length) {
                await this.selectConversation(
                    this.state.conversations[0].id
                );
            } else {
                this.loadSequence++;
                this.state.dashboardId = null;
                this.state.messages = [];
            }
        } catch (error) {
            console.error(
                "Lỗi tải danh sách cuộc trò chuyện:",
                error
            );

            this.notification.add(
                "Không thể tải lịch sử trò chuyện.",
                { type: "danger" }
            );
        }
    }

    // ==========================================
    // 2. CHỌN CUỘC TRÒ CHUYỆN
    // ==========================================

    async selectConversation(id) {
        if (this.state.deleting) {
            return;
        }

        // Không cho đổi chat trong lúc Claude trả lời.
        // Riêng khi xử lý lỗi gửi, cho phép tải lại.
        if (this.state.sending) {
            return;
        }

        const sequence = ++this.loadSequence;

        this.state.dashboardId = id;
        this.state.messages = [];
        this.state.message = "";
        this.state.loading = true;

        try {
            const messages = await this.orm.searchRead(
                "claude.developer.message",
                [
                    ["dashboard_id", "=", id],
                ],
                ["id", "role", "content"],
                {
                    order: "id asc",
                }
            );

            if (sequence !== this.loadSequence) {
                return;
            }

            this.state.messages = messages.map((msg) => ({
                id: msg.id,
                role: msg.role,
                content: msg.content,
            }));
        } catch (error) {
            console.error(
                "Lỗi tải lịch sử tin nhắn:",
                error
            );

            this.notification.add(
                "Không thể tải tin nhắn.",
                { type: "danger" }
            );
        } finally {
            if (sequence === this.loadSequence) {
                this.state.loading = false;
            }
        }
    }

    // ==========================================
    // 3. TẠO CUỘC TRÒ CHUYỆN MỚI
    // ==========================================

    newConversation() {
        if (this.state.sending || this.state.deleting) {
            return;
        }

        this.loadSequence++;

        this.state.dashboardId = null;
        this.state.messages = [];
        this.state.message = "";
        this.state.loading = false;
    }

    // ==========================================
    // 4. GỬI TIN NHẮN VÀ GỌI CLAUDE
    // ==========================================

    async sendMessage() {
        const content = this.state.message.trim();

        if (
            !content ||
            this.state.sending ||
            this.state.loading ||
            this.state.deleting
        ) {
            return;
        }

        this.state.sending = true;

        try {
            // Tạo cuộc trò chuyện nếu chưa có
            if (!this.state.dashboardId) {
                const dashboardIds = await this.orm.create(
                    "claude.developer.dashboard",
                    [{
                        name: content.slice(0, 60),
                        user_id: this.user.userId,
                    }]
                );

                this.state.dashboardId = dashboardIds[0];
            }

            const dashboardId = this.state.dashboardId;

            // Lưu tin nhắn người dùng
            const messageIds = await this.orm.create(
                "claude.developer.message",
                [{
                    dashboard_id: dashboardId,
                    role: "user",
                    content: content,
                }]
            );

            this.state.messages.push({
                id: messageIds[0],
                role: "user",
                content: content,
            });

            this.state.message = "";

            // Gọi Claude Sonnet qua Python
            const answer = await this.orm.call(
                "claude.developer.dashboard",
                "action_ask_claude",
                [[dashboardId]]
            );

            // Python đã lưu câu trả lời vào database
            this.state.messages.push({
                id: answer.id,
                role: answer.role,
                content: answer.content,
            });

        } catch (error) {
            console.error("Lỗi gọi Claude AI:", error);

            this.notification.add(
                "Không thể nhận câu trả lời từ Claude. " +
                "Vui lòng kiểm tra cấu hình API hoặc nhật ký Odoo.",
                { type: "danger" }
            );

            // Đồng bộ lại tin nhắn từ PostgreSQL
            if (this.state.dashboardId) {
                try {
                    const dashboardId = this.state.dashboardId;

                    const messages = await this.orm.searchRead(
                        "claude.developer.message",
                        [
                            ["dashboard_id", "=", dashboardId],
                        ],
                        ["id", "role", "content"],
                        {
                            order: "id asc",
                        }
                    );

                    this.state.messages = messages.map((msg) => ({
                        id: msg.id,
                        role: msg.role,
                        content: msg.content,
                    }));
                } catch (reloadError) {
                    console.error(
                        "Lỗi đồng bộ tin nhắn:",
                        reloadError
                    );
                }
            }
        } finally {
            // Cập nhật sidebar cả khi Claude gặp lỗi
            try {
                await this.refreshConversations();
            } catch (error) {
                console.error(
                    "Lỗi cập nhật sidebar:",
                    error
                );
            }

            this.state.sending = false;
        }
    }

    // ==========================================
    // 5. XÓA CUỘC TRÒ CHUYỆN
    // ==========================================

    deleteConversation(conversationId) {
        if (this.state.sending || this.state.deleting) {
            return;
        }

        const conversation = this.state.conversations.find(
            (item) => item.id === conversationId
        );

        if (!conversation) {
            return;
        }

        // Hộp thoại xác nhận của Odoo
        this.dialog.add(
            ConfirmationDialog,
            {
                title: "Xóa cuộc trò chuyện",
                body:
                    `Bạn có chắc chắn muốn xóa "${conversation.name}"? ` +
                    "Tất cả tin nhắn trong cuộc trò chuyện " +
                    "sẽ bị xóa vĩnh viễn.",
                confirmLabel: "Xóa",
                cancelLabel: "Hủy",
                confirm: async () => {
                    await this.confirmDeleteConversation(
                        conversationId
                    );
                },
            }
        );
    }

    async confirmDeleteConversation(conversationId) {
        if (this.state.sending || this.state.deleting) {
            return;
        }

        this.state.deleting = true;

        try {
            // Xóa dashboard trong PostgreSQL.
            // Tin nhắn được xóa theo ondelete="cascade".
            await this.orm.unlink(
                "claude.developer.dashboard",
                [conversationId]
            );

            // Nếu đang mở chat vừa xóa,
            // hủy các yêu cầu tải cũ
            const deletedCurrentChat =
                this.state.dashboardId === conversationId;

            if (deletedCurrentChat) {
                this.loadSequence++;

                this.state.dashboardId = null;
                this.state.messages = [];
                this.state.message = "";
                this.state.loading = false;
            }

            // Cập nhật danh sách sidebar
            await this.refreshConversations();

            // Chuyển sang cuộc trò chuyện khác
            if (
                deletedCurrentChat &&
                this.state.conversations.length
            ) {
                await this.openConversationAfterDelete(
                    this.state.conversations[0].id
                );
            }

            this.notification.add(
                "Đã xóa cuộc trò chuyện.",
                { type: "success" }
            );
        } catch (error) {
            console.error(
                "Lỗi xóa cuộc trò chuyện:",
                error
            );

            this.notification.add(
                "Không thể xóa cuộc trò chuyện. " +
                "Vui lòng kiểm tra quyền truy cập.",
                { type: "danger" }
            );
        } finally {
            this.state.deleting = false;
        }
    }

    // Chọn chat tiếp theo trong khi đang xóa
    async openConversationAfterDelete(id) {
        const sequence = ++this.loadSequence;

        this.state.dashboardId = id;
        this.state.messages = [];
        this.state.loading = true;

        try {
            const messages = await this.orm.searchRead(
                "claude.developer.message",
                [
                    ["dashboard_id", "=", id],
                ],
                ["id", "role", "content"],
                {
                    order: "id asc",
                }
            );

            if (sequence !== this.loadSequence) {
                return;
            }

            this.state.messages = messages.map((msg) => ({
                id: msg.id,
                role: msg.role,
                content: msg.content,
            }));
        } finally {
            if (sequence === this.loadSequence) {
                this.state.loading = false;
            }
        }
    }
}

registry.category("actions").add(
    "claude_developer_chat",
    ClaudeChat
);
