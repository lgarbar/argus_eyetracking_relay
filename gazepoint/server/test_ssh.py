import paramiko

def test_ssh_connection(host, username, key_path, port=22):
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        print(f'Connecting to {username}@{host}')
        key = paramiko.RSAKey.from_private_key_file(key_path)
        client.connect(hostname=host, username=username, pkey=key, port=port, timeout=10)
        print('Connected successfully!')
    except paramiko.AuthenticationException:
        print("Authentication failed, please verify your credentials.")
    except paramiko.SSHException as sshException:
        print(f"Unable to establish SSH connection: {sshException}")
    except paramiko.BadHostKeyException as badHostKeyException:
        print(f"Unable to verify server's host key: {badHostKeyException}")
    except Exception as e:
        print(f"Exception in connecting: {str(e)}")
    finally:
        client.close()

if __name__ == "__main__":
    test_ssh_connection("10.10.10.4", "AP-CNL", "C:\\Users\\AP-CNL\\.ssh\\id_rsa")
