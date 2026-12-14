"""Run on the host as your own account. Never pass a username or password."""
import argparse
import socket


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["preview","studio","revoke"])
    parser.add_argument("--socket",default="/run/shadow-cauldron/accounts.sock")
    args=parser.parse_args()
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as conn:
        conn.settimeout(4)
        conn.connect(args.socket)
        conn.sendall(args.action.encode("ascii"))
        reply=conn.recv(64).decode("ascii")
    if not reply or reply=="denied":
        raise SystemExit("Access denied for this host account")
    if args.action=="revoke":
        print("Your sessions and pending codes have been revoked.")
    else:
        print("Enter this private, single-use code in your browser within two minutes.")
        print(reply)


if __name__=="__main__":
    main()
