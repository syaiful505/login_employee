# -*- coding: utf-8 -*-
{
    'name': 'Employee NIK Login',
    'version': '20.0.1.0.9',
    'category': 'Human Resources',
    'author': 'Mas sepul',
    'summary': 'Sign in to Odoo with employee NIK and password',
    'description': """
Employee NIK Login
==================

Allows employees to sign in to Odoo using their NIK and employee login
password, authenticating as the Odoo user linked to their employee record.
Multiple employees may share one user; Odoo uses the first employee in the
active company as that user's default employee.
NIK password resets use an email OTP to change only the employee login
password; the Email option uses Odoo's standard reset.
    """,
    'license': 'LGPL-3',
    'images': [
        'images/cover.png',,
    ],
    'depends': ['auth_signup', 'hr', 'mail', 'web'],
    'data': [
        'views/hr_employee_views.xml',
        'views/employee_login_templates.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'login_employee/static/src/xml/employee_navbar.xml',
            'login_employee/static/src/js/employee_navbar.js',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
}

