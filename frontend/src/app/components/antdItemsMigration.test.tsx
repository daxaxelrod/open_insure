import { render, screen } from "@testing-library/react";
import { Card, Collapse } from "antd";
import PolicyMembershipSettings from "./policies/settings/PolicyMembershipSettings";
import { Policy } from "../../redux/reducers/types/commonTypes";

// Smoke tests for the antd 5 `items` / `styles` APIs that replaced
// Tabs.TabPane, Collapse.Panel and Card bodyStyle (all removed in antd 6).
describe("antd items-based APIs", () => {
    it("renders Tabs from items", () => {
        render(<PolicyMembershipSettings policy={{ id: 1 } as Policy} />);
        expect(screen.getByRole("tab", { name: "invites" })).toBeTruthy();
        expect(
            screen.getByText(
                "List of users invited to the policy and their statuses"
            )
        ).toBeTruthy();
    });

    it("renders Collapse labels and open panels from items", () => {
        render(
            <Collapse
                defaultActiveKey={["a"]}
                items={[
                    { key: "a", label: "Question A", children: "Answer A" },
                    { key: "b", label: "Question B", children: "Answer B" },
                ]}
            />
        );
        expect(screen.getByText("Question A")).toBeTruthy();
        expect(screen.getByText("Question B")).toBeTruthy();
        expect(screen.getByText("Answer A")).toBeTruthy();
    });

    it("applies Card styles.body to the body element", () => {
        render(
            <Card styles={{ body: { padding: "1px 2px 3px 4px" } }}>
                content
            </Card>
        );
        expect(screen.getByText("content")).toHaveStyle({
            padding: "1px 2px 3px 4px",
        });
    });
});
