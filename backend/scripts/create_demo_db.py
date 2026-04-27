
#!/usr/bin/env python3
"""
Create demo database for certific.ate
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app import create_app
from models import db, User, CA, Certificate, CRLMetadata
from services.ca_service import CAService
from services.cert_service import CertificateService
from services.crl_service import CRLService
from werkzeug.security import generate_password_hash
import random

app = create_app()

with app.app_context():
    print("🗑️  Dropping all tables...")
    db.drop_all()

    print("📦 Creating tables...")
    db.create_all()

    print("\n👥 Creating users...")
    users = [
        User(username='admin', password_hash=generate_password_hash('admin'),
             email='admin@certific.ate', role='admin'),
        User(username='alice', password_hash=generate_password_hash('alice123'),
             email='alice@certific.ate', role='user'),
        User(username='bob', password_hash=generate_password_hash('bob123'),
             email='bob@certific.ate', role='user'),
    ]
    db.session.add_all(users)
    db.session.commit()
    print(f"✅ {len(users)} users created")

    ca_service = CAService()
    cert_service = CertificateService()
    crl_service = CRLService()

    print("\n📜 Creating Certificate Authorities...")

    # Root CA
    root_ca = ca_service.create_internal_ca(
        descr='Certific.ate Root CA',
        dn={
            'CN': 'Certific.ate Root CA',
            'O': 'Certific.ate Security',
            'OU': 'Certificate Authority',
            'C': 'US',
            'ST': 'California',
            'L': 'San Francisco',
        },
        validity_days=7300,
        key_type='secp384r1',
        digest='sha384',
    )
    print(f"  ✅ {root_ca.descr}")

    # Web Services CA
    web_ca = ca_service.create_internal_ca(
        descr='Certific.ate Web Services CA',
        dn={
            'CN': 'Certific.ate Web Services CA',
            'O': 'Certific.ate Security',
            'OU': 'Web Security',
            'C': 'US',
            'ST': 'California',
            'L': 'San Francisco',
        },
        validity_days=3650,
        key_type='prime256v1',
        digest='sha256',
        caref=root_ca.refid,
    )
    web_ca.cdp_enabled = True
    web_ca.cdp_url = 'https://crl.certific.ate/cdp/{ca_refid}/crl.pem'
    db.session.commit()
    print(f"  ✅ {web_ca.descr} (CDP enabled)")

    # VPN Services CA
    vpn_ca = ca_service.create_internal_ca(
        descr='Certific.ate VPN Services CA',
        dn={
            'CN': 'Certific.ate VPN Services CA',
            'O': 'Certific.ate Security',
            'OU': 'Network Security',
            'C': 'US',
            'ST': 'California',
            'L': 'San Francisco',
        },
        validity_days=3650,
        key_type='4096',
        digest='sha384',
        caref=root_ca.refid,
    )
    vpn_ca.cdp_enabled = True
    vpn_ca.cdp_url = 'https://crl.certific.ate/cdp/{ca_refid}/crl.pem'
    db.session.commit()
    print(f"  ✅ {vpn_ca.descr} (CDP enabled)")

    # Code Signing CA
    code_ca = ca_service.create_internal_ca(
        descr='Certific.ate Code Signing CA',
        dn={
            'CN': 'Certific.ate Code Signing CA',
            'O': 'Certific.ate Security',
            'OU': 'Software Security',
            'C': 'US',
            'ST': 'California',
            'L': 'San Francisco',
        },
        validity_days=2555,
        key_type='4096',
        digest='sha512',
        caref=root_ca.refid,
    )
    print(f"  ✅ {code_ca.descr}")

    print("\n📜 Creating Web Server Certificates...")

    # Wildcard
    wildcard = cert_service.create_certificate(
        descr='*.certific.ate',
        caref=web_ca.refid,
        dn={'CN': '*.certific.ate', 'O': 'Certific.ate Security', 'OU': 'Web Services', 'C': 'US'},
        validity_days=365,
        key_type='prime256v1',
        digest='sha256',
        cert_type='server_cert',
        san_dns=['*.certific.ate', 'certific.ate'],
    )
    print(f"  ✅ {wildcard.common_name}")

    # Web servers
    web_servers = [
        ('www.certific.ate', ['www.certific.ate', 'certific.ate'], []),
        ('api.certific.ate', ['api.certific.ate'], []),
        ('dashboard.certific.ate', ['dashboard.certific.ate'], []),
        ('mail.certific.ate', ['mail.certific.ate', 'smtp.certific.ate'], []),
        ('shop.certific.ate', ['shop.certific.ate'], []),
    ]

    for cn, dns_sans, ip_sans in web_servers:
        cert_service.create_certificate(
            descr=cn,
            caref=web_ca.refid,
            dn={'CN': cn, 'O': 'Certific.ate Security', 'C': 'US'},
            validity_days=730,
            key_type='prime256v1',
            digest='sha256',
            cert_type='server_cert',
            san_dns=dns_sans,
            san_ip=ip_sans if ip_sans else None,
        )
        print(f"  ✅ {cn}")

    print("\n📜 Creating VPN Certificates...")

    # VPN Server
    cert_service.create_certificate(
        descr='vpn.certific.ate',
        caref=vpn_ca.refid,
        dn={'CN': 'vpn.certific.ate', 'O': 'Certific.ate Security', 'C': 'US'},
        validity_days=1095,
        key_type='2048',
        digest='sha256',
        cert_type='server_cert',
        san_dns=['vpn.certific.ate'],
        san_ip=['10.0.0.1'],
    )
    print(f"  ✅ vpn.certific.ate")

    # VPN Clients
    vpn_users = ['alice', 'bob', 'charlie', 'diana']
    for user in vpn_users:
        cert_service.create_certificate(
            descr=f'{user}@certific.ate',
            caref=vpn_ca.refid,
            dn={'CN': f'{user}@certific.ate', 'O': 'Certific.ate Security', 'C': 'US'},
            validity_days=365,
            key_type='2048',
            digest='sha256',
            cert_type='usr_cert',
            san_email=[f'{user}@certific.ate'],
        )
        print(f"  ✅ {user}@certific.ate")

    print("\n📜 Creating Code Signing Certificates...")

    code_signers = [
        'Certific.ate Developers',
        'Certific.ate Release',
        'Alice Developer',
    ]

    for cn in code_signers:
        cert_service.create_certificate(
            descr=cn,
            caref=code_ca.refid,
            dn={'CN': cn, 'O': 'Certific.ate Security', 'C': 'US'},
            validity_days=1095,
            key_type='4096',
            digest='sha512',
            cert_type='usr_cert',
        )
        print(f"  ✅ {cn}")

    print("\n📜 Creating Email (S/MIME) Certificates...")

    emails = ['admin@certific.ate', 'alice@certific.ate', 'security@certific.ate']

    for email in emails:
        cert_service.create_certificate(
            descr=email,
            caref=web_ca.refid,
            dn={'CN': email, 'O': 'Certific.ate Security', 'C': 'US'},
            validity_days=730,
            key_type='2048',
            digest='sha256',
            cert_type='usr_cert',
            san_email=[email],
        )
        print(f"  ✅ {email}")

    print("\n🔄 Generating CRLs...")
    crl_service.generate_crl(web_ca.id)
    crl_service.generate_crl(vpn_ca.id)
    print("  ✅ CRLs generated")

    print("\n🗑️  Revoking some certificates...")
    all_certs = Certificate.query.all()
    to_revoke = random.sample(all_certs, min(3, len(all_certs)))
    reasons = ['keyCompromise', 'superseded', 'cessationOfOperation']

    for i, cert in enumerate(to_revoke):
        cert_service.revoke_certificate(cert.id, reason=reasons[i])
        print(f"  ✅ Revoked: {cert.common_name} ({reasons[i]})")

    print("\n🔄 Regenerating CRLs after revocations...")
    crl_service.generate_crl(web_ca.id)
    crl_service.generate_crl(vpn_ca.id)
    print("  ✅ CRLs updated")

    print("\n" + "="*70)
    print("✅ DEMO DATABASE COMPLETE!")
    print("="*70)
    print(f"🏢 Organization: Certific.ate Security")
    print(f"🌐 Domain: certific.ate")
    print(f"🔐 Slogan: 'We Certific-ate Your Security!'")
    print(f"\n📊 Statistics:")
    print(f"   CAs: {CA.query.count()}")
    print(f"   Certificates: {Certificate.query.count()}")
    print(f"   Active: {Certificate.query.filter_by(revoked=False).count()}")
    print(f"   Revoked: {Certificate.query.filter_by(revoked=True).count()}")
    print(f"   Users: {User.query.count()}")
    print(f"\n🔑 Login: admin / admin")
    print("="*70)

