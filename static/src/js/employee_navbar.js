/** @odoo-module **/


import { Component, onWillDestroy, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { session } from "@web/session";
import { systrayItem } from "@web/webclient/switch_company_menu/switch_company_menu";

export class EmployeeNavbarInfo extends Component {
    static template = "login_employee.EmployeeNavbarInfo";
    props = useProps({});

    setup() {
        this.state = proxy({ now: Date.now() });
        this.timer = setInterval(() => {
            this.state.now = Date.now();
        }, 1000);
        onWillDestroy(() => {
            clearInterval(this.timer);
        });
    }

    get currentDateTime() {
        return new Date(this.state.now).toLocaleString();
    }

    get employeeName() {
        return session.employee_name;
    }
}

registry.category("systray").add(
    "login_employee.EmployeeNavbarInfo",
    { Component: EmployeeNavbarInfo },
    {
        sequence: 2,
        isDisplayed: () => Boolean(session.employee_login),
    }
);

registry.category("systray").add(
    "SwitchCompanyMenu",
    {
        ...systrayItem,
        isDisplayed: () => !session.employee_login,
    },
    { sequence: 1, force: true }
);
