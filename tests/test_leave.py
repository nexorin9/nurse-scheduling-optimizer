from src.models.leave import Leave, LeaveType, LeaveRequest


class TestLeave:
    def test_leave_creation(self):
        leave = Leave(
            nurse_id="N001",
            start_date="2026-05-22",
            end_date="2026-05-24",
            leave_type=LeaveType.ANNUAL,
            reason="休年假",
        )
        assert leave.nurse_id == "N001"
        assert leave.start_date == "2026-05-22"
        assert leave.end_date == "2026-05-24"
        assert leave.leave_type == LeaveType.ANNUAL
        assert leave.reason == "休年假"

    def test_leave_type_enum(self):
        assert LeaveType.ANNUAL.value == "annual"
        assert LeaveType.SICK.value == "sick"
        assert LeaveType.MATERNITY.value == "maternity"
        assert LeaveType.PERSONAL.value == "personal"
        assert LeaveType.UNPAID.value == "unpaid"

    def test_is_on_leave(self):
        leave = Leave(
            nurse_id="N001",
            start_date="2026-05-22",
            end_date="2026-05-24",
            leave_type=LeaveType.ANNUAL,
        )
        assert leave.is_on_leave("2026-05-22") is True
        assert leave.is_on_leave("2026-05-23") is True
        assert leave.is_on_leave("2026-05-24") is True
        assert leave.is_on_leave("2026-05-25") is False
        assert leave.is_on_leave("2026-05-21") is False


class TestLeaveRequest:
    def test_leave_request_creation(self):
        leave1 = Leave(
            nurse_id="N001",
            start_date="2026-05-22",
            end_date="2026-05-24",
            leave_type=LeaveType.ANNUAL,
        )
        leave2 = Leave(
            nurse_id="N002",
            start_date="2026-05-23",
            end_date="2026-05-25",
            leave_type=LeaveType.SICK,
        )
        request = LeaveRequest(leaves=[leave1, leave2])
        assert len(request.leaves) == 2

    def test_get_leaves_for_nurse(self):
        leave1 = Leave(
            nurse_id="N001",
            start_date="2026-05-22",
            end_date="2026-05-24",
            leave_type=LeaveType.ANNUAL,
        )
        leave2 = Leave(
            nurse_id="N002",
            start_date="2026-05-23",
            end_date="2026-05-25",
            leave_type=LeaveType.SICK,
        )
        leave3 = Leave(
            nurse_id="N001",
            start_date="2026-05-28",
            end_date="2026-05-30",
            leave_type=LeaveType.PERSONAL,
        )
        request = LeaveRequest(leaves=[leave1, leave2, leave3])

        n001_leaves = request.get_leaves_for_nurse("N001")
        assert len(n001_leaves) == 2

        n002_leaves = request.get_leaves_for_nurse("N002")
        assert len(n002_leaves) == 1

    def test_get_nurses_on_leave(self):
        leave1 = Leave(
            nurse_id="N001",
            start_date="2026-05-22",
            end_date="2026-05-24",
            leave_type=LeaveType.ANNUAL,
        )
        leave2 = Leave(
            nurse_id="N002",
            start_date="2026-05-23",
            end_date="2026-05-25",
            leave_type=LeaveType.SICK,
        )
        request = LeaveRequest(leaves=[leave1, leave2])

        # 2026-05-22: 只有 N001 在休假
        nurses_on_22 = request.get_nurses_on_leave("2026-05-22")
        assert "N001" in nurses_on_22
        assert "N002" not in nurses_on_22

        # 2026-05-23: N001 和 N002 都在休假
        nurses_on_23 = request.get_nurses_on_leave("2026-05-23")
        assert "N001" in nurses_on_23
        assert "N002" in nurses_on_23

        # 2026-05-26: 没有人休假
        nurses_on_26 = request.get_nurses_on_leave("2026-05-26")
        assert len(nurses_on_26) == 0

    def test_empty_leave_request(self):
        request = LeaveRequest(leaves=[])
        assert len(request.get_nurses_on_leave("2026-05-22")) == 0
        assert len(request.get_leaves_for_nurse("N001")) == 0
