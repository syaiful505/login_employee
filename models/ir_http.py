# -*- coding: utf-8 -*-

from odoo import models
from odoo.http import request


class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    def session_info(self):
        result = super().session_info()
        employee_id = request.session.get('employee_id')
        employee_login = request.session.get('employee_login')
        if employee_login and employee_id and request.session.uid:
            employee = self.env['hr.employee'].sudo().browse(employee_id).exists()
            if (employee and employee.active
                    and employee.user_id.id == request.session.uid
                    and employee.employee_nik == request.session.get('employee_nik')):
                result.update({
                    'employee_login': True,
                    'employee_name': employee.name,
                })
        return result
