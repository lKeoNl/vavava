@app.route('/reg', methods=['GET', 'POST'])
def reg():
    try:
        # Логируем начало регистрации с больше контекста
        app.logger.info(
            f"REG START - Method: {request.method} - "
            f"IP: {request.remote_addr} - "
            f"User-Agent: {request.user_agent}"
        )

        if request.method == 'POST':
            data = request.get_json() if request.is_json else request.form

            name = data.get('name', '').strip()
            email = data.get('email', '').strip()
            login = data.get('login', '').strip()
            password = data.get('password', '').strip()
            confirm_password = data.get('confirm_password', '').strip()

            # Логируем полученные данные (без пароля!)
            app.logger.debug(
                f"REG DATA - Name: {name} - "
                f"Email: {email} - "
                f"Login: {login} - "
                f"HasPassword: {bool(password)}"
            )

            errors = {}

            # Валидация (оставляем как есть, но добавляем логирование ошибок)
            validation_errors = []

            if not name:
                errors['name'] = 'Заполните обязательное поле'
                validation_errors.append('empty_name')
            elif len(name) > 20 or not re.match(r'^[А-Яа-яЁё\s]+$', name):
                errors['name'] = 'Некорректное имя'
                validation_errors.append('invalid_name')

            if not email:
                errors['email'] = 'Заполните обязательное поле'
                validation_errors.append('empty_email')
            elif not re.match(r'^[^@]+@[^@]+\.[^@]+$', email):
                errors['email'] = 'Некорректный email'
                validation_errors.append('invalid_email')

            if not login:
                errors['login'] = 'Заполните обязательное поле'
                validation_errors.append('empty_login')
            elif len(login) > 20 or not re.match(r'^[А-Яа-яЁё0-9]+$', login):
                errors['login'] = 'Некорректный логин'
                validation_errors.append('invalid_login')

            if not password:
                errors['password'] = 'Заполните обязательное поле'
                validation_errors.append('empty_password')
            elif len(password) < 6 or not re.search(r'[А-ЯA-Z]', password):
                errors['password'] = 'Пароль должен содержать хотя бы 6 символов и одну заглавную букву'
                validation_errors.append('weak_password')

            if not confirm_password:
                errors['confirm_password'] = 'Заполните обязательное поле'
                validation_errors.append('empty_confirm')
            elif confirm_password != password:
                errors['confirm_password'] = 'Пароли не совпадают'
                validation_errors.append('password_mismatch')

            # Логируем ошибки валидации
            if validation_errors:
                app.logger.info(
                    f"REG VALIDATION FAILED - "
                    f"Errors: {validation_errors} - "
                    f"Email: {email} - "
                    f"IP: {request.remote_addr}"
                )

            try:
                conn = get_db()
                cursor = conn.cursor()

                cursor.execute("SELECT 1 FROM users WHERE email = %s", (email,))
                if cursor.fetchone():
                    errors['email'] = 'Этот email уже используется'
                    app.logger.warning(
                        f"REG DUPLICATE EMAIL - "
                        f"Email: {email} - "
                        f"IP: {request.remote_addr}"
                    )

                cursor.execute("SELECT 1 FROM users WHERE login = %s", (login,))
                if cursor.fetchone():
                    errors['login'] = 'Этот логин уже используется'
                    app.logger.warning(
                        f"REG DUPLICATE LOGIN - "
                        f"Login: {login} - "
                        f"IP: {request.remote_addr}"
                    )

            except Exception as db_error:
                app.logger.error(
                    f"REG DB ERROR - "
                    f"Error: {str(db_error)} - "
                    f"Email: {email} - "
                    f"IP: {request.remote_addr}"
                )
                errors['general'] = 'Ошибка проверки данных'
                conn.close()
                return _return_registration_response(errors, request.is_json)

            if errors:
                conn.close()
                app.logger.info(
                    f"REG FAILED - "
                    f"Total errors: {len(errors)} - "
                    f"Email: {email} - "
                    f"IP: {request.remote_addr}"
                )
                return _return_registration_response(errors, request.is_json)

            try:
                hashed_password = generate_password_hash(password)
                cursor.execute(
                    "INSERT INTO users (name, email, login, password_hash) VALUES (%s, %s, %s, %s)",
                    (name, email, login, hashed_password)
                )
                conn.commit()

                # Получаем ID нового пользователя
                cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
                user_id = cursor.fetchone()[0]

                conn.close()

                # Успешная регистрация
                app.logger.info(
                    f"REG SUCCESS - "
                    f"UserID: {user_id} - "
                    f"Email: {email} - "
                    f"Login: {login} - "
                    f"IP: {request.remote_addr}"
                )

                return _return_success_response(request.is_json)

            except Exception as insert_error:
                conn.close()
                app.logger.error(
                    f"REG CREATE ERROR - "
                    f"Error: {str(insert_error)} - "
                    f"Email: {email} - "
                    f"IP: {request.remote_addr}"
                )
                errors['general'] = 'Ошибка создания пользователя'
                return _return_registration_response(errors, request.is_json)

        # GET-запрос
        errors = session.pop('errors', {})
        app.logger.debug("REG FORM DISPLAYED")
        return render_template('reg.html', errors=errors)

    except Exception as e:
        app.logger.error(
            f"REG CRITICAL ERROR - "
            f"Error: {str(e)} - "
            f"IP: {request.remote_addr}"
        )
        return render_template('error.html', error="Произошла ошибка"), 500