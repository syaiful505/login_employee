# -*- coding: utf-8 -*-

import html
import logging
import secrets
import time
from datetime import timedelta

from odoo import _, fields, http
from odoo.addons.base.models.ir_mail_server import MailDeliveryException
from odoo.addons.auth_signup.controllers.main import AuthSignupHome
from odoo.addons.web.controllers.home import Home
from odoo.exceptions import UserError
from odoo.http import request

from ..models.hr_employee import (
    _hash_employee_password,
    _verify_employee_password,
)

_logger = logging.getLogger(__name__)

EMPLOYEE_SESSION_KEYS = (
    'employee_login',
    'employee_id',
    'employee_name',
    'employee_nik',
)
RESET_VERIFIED_SESSION_KEY = 'employee_reset_verified'
OTP_LIFETIME_MINUTES = 10
OTP_MAX_ATTEMPTS = 5
RESET_VERIFICATION_LIFETIME_SECONDS = 600


def _find_employee_by_nik(Employee, nik):
    if not nik:
        return Employee.browse()
    employees = Employee.search([
        ('employee_nik', '=', nik),
        ('active', '=', True),
    ], limit=2)
    return employees if len(employees) == 1 else Employee.browse()


def _send_employee_reset_otp(employee):
    email_from = request.env['ir.config_parameter'].sudo().get_str(
        'email_from'
    )
    if not email_from or not email_from.strip():
        raise UserError(_("System parameter 'email_from' is not configured."))

    otp = '%04d' % secrets.randbelow(10_000)
    expires = fields.Datetime.now() + timedelta(minutes=OTP_LIFETIME_MINUTES)
    employee.write({
        'login_reset_otp_hash': _hash_employee_password(otp),
        'login_reset_otp_expiration': expires,
        'login_reset_otp_attempts': 0,
    })
    mail = request.env['mail.mail'].sudo().create({
        'email_from': email_from.strip(),
        'email_to': employee.work_email,
        'subject': 'OTP RESET PASSWORD',
        'body_html': (
            '<h2>OTP RESET PASSWORD</h2>'
            '<p>Hello %s,</p>'
            '<p>Your password reset OTP is <strong>%s</strong>.</p>'
            '<p>This OTP expires in %s minutes and can only be used once. '
            'Do not share it with anyone.</p>'
            '<p>If you did not request this, you can ignore this email.</p>'
        ) % (
            html.escape(employee.name),
            otp,
            OTP_LIFETIME_MINUTES,
        ),
        'auto_delete': True,
    })
    mail.send(raise_exception=True)


def _clear_reset_verification():
    request.session.pop(RESET_VERIFIED_SESSION_KEY, None)


def _clear_employee_reset_otp(employee):
    employee.write({
        'login_reset_otp_hash': False,
        'login_reset_otp_expiration': False,
        'login_reset_otp_attempts': 0,
    })


class EmployeeWebLogin(Home):

    @http.route()
    def web_login(self, redirect=None, **kw):
        login = (request.params.get('login') or '').strip()
        response = super().web_login(redirect=redirect, **kw)
        if (
            request.params.get('employee_reset_success') == '1'
            and hasattr(response, 'qcontext')
        ):
            response.qcontext['employee_reset_success'] = True
        if (request.httprequest.method == 'POST'
                and request.params.get('login_success')
                and request.session.uid
                and login):
            employee = request.env['hr.employee'].sudo().search([
                ('employee_nik', '=', login),
                ('active', '=', True),
                ('user_id', '=', request.session.uid),
            ], limit=1)
            if employee:
                request.session.update({
                    'employee_login': True,
                    'employee_id': employee.id,
                    'employee_name': employee.name,
                    'employee_nik': employee.employee_nik,
                })
        return response


class EmployeePasswordReset(AuthSignupHome):

    def get_auth_signup_qcontext(self):
        qcontext = super().get_auth_signup_qcontext()
        reset_method = (request.params.get('reset_method') or 'nik').strip().lower()
        qcontext['reset_method'] = (
            reset_method if reset_method in {'nik', 'email'} else 'nik'
        )
        reset_stage = request.params.get('reset_stage') or 'request'
        qcontext['reset_stage'] = (
            reset_stage
            if qcontext['reset_method'] == 'nik'
            and reset_stage in {'request', 'verify', 'update'}
            else 'request'
        )
        return qcontext

    @http.route()
    def web_auth_reset_password(self, *args, **kw):
        qcontext = self.get_auth_signup_qcontext()
        if (
            request.httprequest.method == 'POST'
            and not qcontext.get('token')
            and qcontext.get('reset_password_enabled')
            and 'error' not in qcontext
        ):
            if qcontext['reset_method'] != 'nik':
                _clear_reset_verification()
            else:
                nik = (qcontext.get('login') or '').strip()
                if qcontext['reset_stage'] == 'request':
                    self._request_employee_reset_otp(qcontext, nik)
                elif qcontext['reset_stage'] == 'verify':
                    self._verify_employee_reset_otp(qcontext, nik)
                elif qcontext['reset_stage'] == 'update':
                    response = self._update_employee_password(qcontext, nik)
                    if response:
                        return response
                return self._render_reset_password(qcontext)
        return super().web_auth_reset_password(*args, **kw)

    def _render_reset_password(self, qcontext):
        response = request.render('auth_signup.reset_password', qcontext)
        response.headers['X-Frame-Options'] = 'SAMEORIGIN'
        response.headers['Content-Security-Policy'] = "frame-ancestors 'self'"
        return response

    def _request_employee_reset_otp(self, qcontext, nik):
        _clear_reset_verification()
        if not nik:
            qcontext['error'] = _('Please enter your NIK.')
            return

        employee = _find_employee_by_nik(
            request.env['hr.employee'].sudo(),
            nik,
        )
        if employee and employee.work_email:
            try:
                _send_employee_reset_otp(employee)
            except (MailDeliveryException, UserError):
                _clear_employee_reset_otp(employee)
                _logger.exception(
                    'Could not send employee password reset OTP for employee id %s.',
                    employee.id,
                )
                qcontext['error'] = _(
                    'The OTP email could not be sent. Please contact the administrator.'
                )
                return
        elif employee:
            _clear_employee_reset_otp(employee)
            _logger.warning(
                'Employee password reset was requested for employee id %s '
                'without a work email address.',
                employee.id,
            )

        qcontext.update({
            'login': nik,
            'reset_stage': 'verify',
            'otp_notice': _(
                'If an active employee with this NIK has a work email, '
                'a 4-digit OTP has been sent.'
            ),
        })

    def _verify_employee_reset_otp(self, qcontext, nik):
        employee = _find_employee_by_nik(
            request.env['hr.employee'].sudo(),
            nik,
        )
        now = fields.Datetime.now()
        if (
            not employee
            or not employee.login_reset_otp_hash
            or not employee.login_reset_otp_expiration
        ):
            qcontext['error'] = _('The OTP is invalid or expired. Request a new one.')
            qcontext['reset_stage'] = 'request'
            return

        if employee.login_reset_otp_expiration <= now:
            _clear_employee_reset_otp(employee)
            qcontext['error'] = _('The OTP is invalid or expired. Request a new one.')
            qcontext['reset_stage'] = 'request'
            return

        otp = (request.params.get('otp') or '').strip()
        if (
            len(otp) != 4
            or not otp.isdigit()
            or not _verify_employee_password(employee.login_reset_otp_hash, otp)
        ):
            attempts = employee.login_reset_otp_attempts + 1
            if attempts >= OTP_MAX_ATTEMPTS:
                _clear_employee_reset_otp(employee)
                qcontext['error'] = _(
                    'Too many incorrect OTP attempts. Request a new OTP.'
                )
                qcontext['reset_stage'] = 'request'
            else:
                employee.write({'login_reset_otp_attempts': attempts})
                qcontext['error'] = _('The OTP is incorrect.')
                qcontext['reset_stage'] = 'verify'
            qcontext['login'] = nik
            return

        _clear_employee_reset_otp(employee)
        request.session[RESET_VERIFIED_SESSION_KEY] = {
            'employee_id': employee.id,
            'expires_at': int(time.time()) + RESET_VERIFICATION_LIFETIME_SECONDS,
        }
        qcontext.update({
            'login': nik,
            'reset_stage': 'update',
            'otp_notice': _('OTP verified. You can now set a new password.'),
        })

    def _update_employee_password(self, qcontext, nik):
        verification = request.session.get(RESET_VERIFIED_SESSION_KEY)
        if (
            not isinstance(verification, dict)
            or not isinstance(verification.get('expires_at'), int)
            or verification['expires_at'] <= int(time.time())
        ):
            _clear_reset_verification()
            qcontext['error'] = _('OTP verification expired. Request a new OTP.')
            qcontext['reset_stage'] = 'request'
            return

        employee_id = verification.get('employee_id')
        if not isinstance(employee_id, int):
            _clear_reset_verification()
            qcontext['error'] = _('OTP verification is invalid. Request a new OTP.')
            qcontext['reset_stage'] = 'request'
            return
        employee = request.env['hr.employee'].sudo().browse(employee_id).exists()
        if not employee or not employee.active or employee.employee_nik != nik:
            _clear_reset_verification()
            qcontext['error'] = _('OTP verification is invalid. Request a new OTP.')
            qcontext['reset_stage'] = 'request'
            return

        password = request.params.get('new_password') or ''
        confirmation = request.params.get('confirm_password') or ''
        if len(password) < 8:
            qcontext['error'] = _('Use a password with at least 8 characters.')
        elif password != confirmation:
            qcontext['error'] = _('The passwords do not match.')
        else:
            employee.write({'employee_login_password': password})
            _clear_employee_reset_otp(employee)
            _clear_reset_verification()
            return request.redirect('/web/login?employee_reset_success=1')

        qcontext.update({
            'login': nik,
            'reset_stage': 'update',
        })


class EmployeeLoginController(http.Controller):

    @http.route(
        '/employee/login',
        type='http',
        auth='public',
        methods=['GET', 'POST'],
        csrf=True,
    )
    def employee_login(self, **post):
        if request.httprequest.method == 'GET':
            return request.render(
                'login_employee.employee_login',
                {'error': False},
            )

        nik = (post.get('nik') or '').strip()
        password = post.get('password') or ''
        for key in EMPLOYEE_SESSION_KEYS:
            request.session.pop(key, None)
        employee = request.env['hr.employee'].sudo().search(
            [('employee_nik', '=', nik), ('active', '=', True)],
            limit=2,
        )
        if len(employee) != 1 or not _verify_employee_password(
                employee.employee_login_password if employee else False,
                password):
            return request.render(
                'login_employee.employee_login',
                {'error': 'The NIK or password is incorrect.'},
            )

        request.session.update({
            'employee_login': True,
            'employee_id': employee.id,
            'employee_name': employee.name,
            'employee_nik': employee.employee_nik,
        })
        return request.redirect('/employee/home')

    @http.route(
        '/employee/home',
        type='http',
        auth='public',
        methods=['GET'],
    )
    def employee_home(self, **kwargs):
        if not request.session.get('employee_login'):
            return request.redirect('/employee/login')
        employee = request.env['hr.employee'].sudo().browse(
            request.session.get('employee_id')
        ).exists()
        if (not employee or not employee.active
                or employee.employee_nik != request.session.get('employee_nik')):
            for key in EMPLOYEE_SESSION_KEYS:
                request.session.pop(key, None)
            return request.redirect('/employee/login')
        return request.render(
            'login_employee.employee_home',
            {
                'employee_name': employee.name,
                'employee_id': employee.id,
                'employee_nik': employee.employee_nik,
            },
        )

    @http.route(
        '/employee/logout',
        type='http',
        auth='public',
        methods=['POST'],
        csrf=True,
    )
    def employee_logout(self, **kwargs):
        for key in EMPLOYEE_SESSION_KEYS:
            request.session.pop(key, None)
        return request.redirect('/employee/login')

    @http.route(
        '/employee/reset',
        type='http',
        auth='public',
        methods=['GET', 'POST'],
        csrf=True,
    )
    def employee_reset_request(self, **post):
        return request.redirect('/web/reset_password')

