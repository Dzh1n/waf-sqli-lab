# -*- coding: utf-8 -*-

import asyncpg, traceback, json, datetime, nest_asyncio, asyncio, gnupg, ssl, uuid
nest_asyncio.apply()

conn            = ''
db_config_local = {}

MAIL = None
PASSPHRASE = None
PUBLIC_KEY = None
PRIVATE_KEY = None

ctx = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

def encrypt_message(message, recipient, open_key):
    try:
        gpg = gnupg.GPG()
        gpg.encoding = 'utf-8'
        import_result = gpg.import_keys(open_key)
        if import_result.count > 0:
            gpg.trust_keys(fingerprints=import_result.fingerprints[0], trustlevel='TRUST_ULTIMATE')
        encrypted_data = gpg.encrypt(message, recipient)
        return str(encrypted_data) if str(encrypted_data) != '' else message
    except:
        print(traceback.format_exc(), '\nDATA: {0}\n\n'.format([message]), 'encrypt_message\n\n')
        return message

def decrypt_message(encrypted_message, private_key, passphrase):
    try:
        gpg = gnupg.GPG()
        gpg.import_keys(private_key)
        decrypted_data = gpg.decrypt(encrypted_message, passphrase=passphrase)
        return str(decrypted_data)

    except:
        print(traceback.format_exc(), '\nDATA: {0}\n\n'.format([encrypted_message]), 'decrypt_message\n\n')
        return encrypted_message

async def async_connection_db(db_host, user_name, user_password, db_name, SSL=False):
    connection_db = None
    try:
        connection_db = await asyncpg.connect(
            host=db_host,
            user=user_name,
            password=user_password,
            database=db_name,
            ssl = None if not SSL else ctx
        )

    except Exception: print(traceback.format_exc(), '\nDATA: {0}\n\n'.format([db_host, user_name, user_password, db_name]), 'connection_db\n\n')
    return connection_db

# UPDATE-----------------------------------------------------------------------

async def ASYNC_UPDATE(table: str, conn_y = None, **kwargs):
    """

    Parameters
    ----------
    table : Table name BD.
    **kwargs : Set w_s - 'where_status' True/False,
        w_c - 'where_column' always if True status,
        w_d - 'where_data' always if True status,
        add - addition to the request,
        '%column' = '%data',
        name_column, data_column = '%key', '%data',
        pgp_d = ['%column'].

    Returns
    -------
    None.

    """
    try:
        if conn_y == None:
            conn = await async_connection_db(db_host=db_config_local["psql"]["host"], user_name=db_config_local["psql"]["user"],
                                             user_password=db_config_local["psql"]["pass"],
                                             db_name=db_config_local["psql"]["database"])
        else:
            conn = conn_y
        await update(table, conn, kwargs)

    except Exception:
        print("ASYNC_UPDATE", traceback.format_exc())
    finally:
        await conn.close() if conn_y == None else None

async def update(table, conn, kwargs):
    column_data = ['name_column', 'data_column', 'add', 'w_s', 'w_c', 'w_d', 'int', 'pgp_d', 'j_s', 'j_c', 'j_d'] # Добавлены ключи для json_set
    if kwargs.get('pgp_d') != None and type(kwargs.get('pgp_d')) == list and (MAIL != None and PUBLIC_KEY != None):
        kwargs.update({column: encrypt_message(str(kwargs.get(column)), MAIL, PUBLIC_KEY) for column in kwargs.get('pgp_d')})
    name_column, data_column = kwargs.get('name_column'), kwargs.get('data_column')

    # Параметры для SET части
    set_params = {k: v for k, v in kwargs.items() if k not in column_data}
    set_clauses = [f'''{set_name}=${i + 1}''' for i, set_name in enumerate(set_params.keys())]
    set_values = list(set_params.values())

    if name_column != None and data_column != None:
         # Если есть name_column и data_column, добавляем их в SET часть
         set_clauses.append(f"{name_column}=${len(set_values) + 1}")
         set_values.append(data_column)

    if kwargs.get('j_s'):
        # Обработка json_set - предполагаем, что j_c - колонка, j_d - данные (словарь/список)
        if kwargs.get('w_s'):
             # Используем отдельный execute для json_set с where
             await conn.execute(
                 f"UPDATE {table} SET {kwargs.get('j_c')} = $1 WHERE {kwargs.pop('w_c')} = $2 {kwargs.get('add') if kwargs.get('add') != None else ''}",
                 json.dumps(kwargs.get('j_d')), kwargs.pop('w_d') # Передаем данные json и условие where
             )
        else:
            # Используем отдельный execute для json_set без where
             await conn.execute(
                 f"UPDATE {table} SET {kwargs.get('j_c')} = $1 {kwargs.get('add') if kwargs.get('add') != None else ''}",
                 json.dumps(kwargs.get('j_d')) # Передаем данные json
             )
    else:
        # Стандартный UPDATE
        query = f"""UPDATE {table} SET {', '.join(set_clauses)}"""
        values = set_values

        if kwargs.get('w_s'):
            query += f""" WHERE {kwargs.pop('w_c')} = ${len(values) + 1}"""
            where_data = kwargs.pop('w_d')
            values.append(int(where_data) if kwargs.get('int') else where_data) # Передаем нативное значение или преобразуем в int при необходимости

        if kwargs.get('add') != None:
            query += f" {kwargs.get('add')}"

        await conn.execute(query, *values)


# INSERT-----------------------------------------------------------------------

async def ASYNC_INSERT(table: str, conn_y = None, **kwargs):
    """

    Parameters
    ----------
    table : Table name BD.
    **kwargs : '%columns' = '%values',
        add - addition to the request,
        pgp_d = ['%column'].

    Returns
    -------
    None.

    """
    try:
        if conn_y == None:
            conn = await async_connection_db(db_host=db_config_local["psql"]["host"], user_name=db_config_local["psql"]["user"],
                                             user_password=db_config_local["psql"]["pass"],
                                             db_name=db_config_local["psql"]["database"])
        else:
            conn = conn_y
        await insert(table, conn, kwargs)

    except Exception:
        print("ASYNC_INSERT", traceback.format_exc())
    finally:
        await conn.close() if conn_y == None else None


async def insert(table, conn, kwargs):
    column_data = ['add', 'pgp_d']
    if kwargs.get('pgp_d') != None and type(kwargs.get('pgp_d')) == list and (MAIL != None and PUBLIC_KEY != None):
        kwargs.update({column: encrypt_message(str(kwargs.get(column)), MAIL, PUBLIC_KEY) for column in kwargs.get('pgp_d')})

    # Отделяем имена колонок и значения для вставки
    columns_to_insert = [column_name for column_name, column_value in kwargs.items() if column_name not in column_data]
    values_to_insert = [column_value for column_name, column_value in kwargs.items() if column_name not in column_data]

    # Формируем плейсхолдеры для VALUES
    placeholders = [f"${i + 1}" for i in range(len(values_to_insert))]

    await conn.execute(
        f"""INSERT INTO {table} ({', '.join(columns_to_insert)}) VALUES ({', '.join(placeholders)}) {kwargs.get('add') if kwargs.get('add') != None else ''}""",
        *values_to_insert # Передаем нативные значения
    )

# DELETE-----------------------------------------------------------------------

async def ASYNC_DELETE(table: str, conn_y = None, **kwargs):
    """

    Parameters
    ----------
    table : Table name BD.
    **kwargs : '%where_column' = '%where_data',
        add - addition to the request.
        delete_all - delete all data

    Returns
    -------
    None.

    """
    try:
        if conn_y == None:
            conn = await async_connection_db(db_host=db_config_local["psql"]["host"], user_name=db_config_local["psql"]["user"],
                                             user_password=db_config_local["psql"]["pass"],
                                             db_name=db_config_local["psql"]["database"])
        else:
            conn = conn_y
        await delete(table, conn, kwargs)

    except Exception:
        print("ASYNC_DELETE", traceback.format_exc())
    finally:
        await conn.close() if conn_y == None else None


async def delete(table, conn, kwargs):
    if kwargs.get('delete_all'):
        await conn.execute(
            f"DELETE FROM {table}")
    else:
         # Предполагаем, что первое key=value в kwargs - это условие WHERE
        where_column, where_data = list(kwargs.items())[0]
        query = f"DELETE FROM {table} WHERE {where_column} = $1"
        params = [int(where_data) if kwargs.get('int') else where_data]

        if kwargs.get('add') != None:
            query += f" {kwargs.get('add')}"

        await conn.execute(query, *params)


# SELECT-----------------------------------------------------------------------

async def ASYNC_SELECT(table: str, column: list, conn_y = None, **kwargs):
    """"

    Parameters
    ----------
    table : Table name BD.
    column : List table columns
    **kwargs : Set w_s - 'where_status' True/False,
        w_c - 'where_column' always if True status,
        w_d - 'where_data' always if True status,
        add - addition to the request,
        pgp_d = ['%column'],
        en_w_d - 'encrypt_where_data' True/False.

    Returns
    -------
    Data.

    """
    try:
        if conn_y == None:
            conn = await async_connection_db(db_host=db_config_local["psql"]["host"], user_name=db_config_local["psql"]["user"],
                                             user_password=db_config_local["psql"]["pass"],
                                             db_name=db_config_local["psql"]["database"])
        else:
            conn = conn_y
        return await select(table, column, conn, kwargs)

    except Exception:
        print("ASYNC_SELECT:", traceback.format_exc())
    finally:
        await conn.close() if conn_y == None else None


async def select(table, column, conn, kwargs):
    if kwargs.get('en_w_d'):
        kwargs.update({'w_d': encrypt_message(str(kwargs.get('w_d')), MAIL, PUBLIC_KEY)})

    query = f"SELECT {', '.join(column)} FROM {table}"
    params = []

    if kwargs.get('w_s'):
        query += f" WHERE {kwargs.pop('w_c')} = $1"
        where_data = kwargs.pop('w_d')
        params.append(int(where_data) if kwargs.get('int') else where_data) # Передаем нативное значение или преобразуем в int при необходимости

    if kwargs.get('add') != None:
        query += f" {kwargs.get('add')}"

    result = await conn.fetch(query, *params)

    if kwargs.get('pgp_d') != None and type(kwargs.get('pgp_d')) == list and (MAIL != None and PASSPHRASE != None and PUBLIC_KEY != None and PRIVATE_KEY != None):
        new_result = []
        for r in result:
            new_row = dict(r)
            for pgp_column in kwargs.get('pgp_d'):
                # Проверяем, что значение не None перед попыткой дешифрования
                if new_row.get(pgp_column) is not None:
                     new_row[pgp_column] = decrypt_message(new_row[pgp_column], PRIVATE_KEY, PASSPHRASE)
            new_result.append(new_row)
        result = new_result

    return result


async def test_main():
    global db_config_local, MAIL, PASSPHRASE, PUBLIC_KEY, PRIVATE_KEY
    # Добавьте здесь ваш код для тестирования функций БД при необходимости

if __name__ == "__main__":
    loop = asyncio.get_event_loop()
    loop.run_until_complete(test_main())