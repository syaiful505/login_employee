# -*- coding: utf-8 -*-

from odoo import api, models
from odoo.exceptions import AccessDenied
from odoo.http import request

from .hr_employee import _verify_employee_password


class ResUsers(models.Model):
    _inherit = 'res.users'

    @api.depends('employee_ids')
    @api.depends_context('company', 'uid')
    def _compute_company_employee(self):
        employee_per_user = dict(self.env['hr.employee'].sudo()._read_group(
            domain=[('user_id', 'in', self.ids), ('company_id', '=', self.env.company.id)],
            groupby=['user_id'],
            aggregates=['id:recordset'],
        ))

        for user in self:
            employee = employee_per_user.get(user, self.env['hr.employee'])
            if user != self.env.user and not self.env.su:
                employee = employee.filtered(lambda e: e.has_access('read'))
            user.employee_id = employee.sorted('id')[:1]

    def _login(self, credential, user_agent_env):
        login = credential.get('login', '')
        if (credential.get('type') != 'password'
                or not user_agent_env
                or not user_agent_env.get('interactive')
                or not login):
            return super()._login(credential, user_agent_env)

        employee = self.env['hr.employee'].sudo().search([
            ('employee_nik', '=', login.strip()),
            ('active', '=', True),
        ], limit=2)
        if not employee:
            return super()._login(credential, user_agent_env)

        with self._assert_can_auth(user=login):
            if len(employee) != 1 or not _verify_employee_password(
                    employee.employee_login_password,
                    credential.get('password')):
                raise AccessDenied()

            user = employee.user_id
            if not user or not user.active:
                raise AccessDenied()

            user = user.with_user(user).sudo()
            tz = request.cookies.get('tz') if request else None
            if tz and not user.tz and not user.login_date:
                user.tz = tz
            user._update_last_login()

        return {
            'uid': user.id,
            'auth_method': 'password',
            'mfa': 'default',
        }
