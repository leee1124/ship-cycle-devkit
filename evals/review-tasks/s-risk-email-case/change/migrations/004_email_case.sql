-- Where the lowercase address is taken, the account keeps the one it has.
UPDATE OR IGNORE users SET email = lower(email);
