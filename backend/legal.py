"""Public notices, rendered from real operator settings, not invented legal identity."""
from . import seo
def render(origin,d,kind):
    e=seo.e
    operator=d.get("operator_name") or "Operator details not yet configured"
    contact=d.get("contact_email") or "Contact not yet configured"
    details='<p><strong>Operator:</strong> '+e(operator)+'<br><strong>Address:</strong> '+e(d.get("operator_address") or "Not yet configured")+'<br><strong>Contact:</strong> '+e(contact)+'</p>'
    warning="" if all(d.get(k) for k in ("operator_name","operator_address","contact_email")) else '<p><strong>Launch notice: complete the operator identity and review these notices before accepting public registrations or payments.</strong></p>'
    if kind=="privacy":
        title="Privacy policy"
        parts=[("Information we process","Account names and email, password hashes, session identifiers, verified business mobile and Firebase UID, business and creator listings, messages, reviews, travel journal, orders, payment references and limited aggregate event counts. Device-local preferences and guest travel data remain in your browser. Location is requested only when you choose nearby discovery."),
        ("Why we use it","Provide accounts and tourism discovery, authenticate users, moderate content, manage availability, route inquiries and payments, prevent abuse, maintain audit and transaction records, and respond to support requests."),
        ("Providers and publication","Firebase processes phone authentication. SMTP providers deliver requested account emails. Razorpay or the merchant processes hosted payments; MPGhoomo does not receive card or UPI credentials. Published listings and approved reviews are public. Opt-in contact numbers are public; private verified mobile numbers are not automatically published. External media and map links can contact third parties."),
        ("Advertising and browser choices","Local advertisements are labeled. Google ads are optional and require separate configuration and applicable consent controls. Browser settings may retain language and ad preference. Change your ad preference on the homepage."),
        ("Retention and account deletion","Delete your account in your workspace using your password. Open orders or refunds must be resolved first. Profile data is pseudonymized or removed, listings unpublished, private inquiries and travel/review data removed. Pseudonymized transaction and audit records remain for accounting, dispute and security purposes. External providers and backups require separate retention handling; contact the operator for access, correction, deletion or grievance requests."),
        ("Security and contact","HTTPS, hashed passwords, restricted sessions, admin MFA and access controls are used in production. No system can guarantee absolute security. Contact the operator with privacy questions or requests.")]
    else:
        title="Terms of use, bookings and cancellation"
        parts=[("Service","MPGhoomo is an independent tourism discovery and local-business listing platform. Browsing is free. Editorial data and approximate directions are not guarantees of opening, safety, travel time or availability."),
        ("Contributors","Publish accurate information, own or have permission for media, and use only opt-in public contact details. Mobile verification is not verification of business ownership. Misleading, harmful or infringing content may be rejected or removed."),
        ("Booking and payments","Only explicitly bookable accommodation and vehicle offers have date-wise inventory. End date is excluded. Review the total and business conditions before reserving. Pay at the property or use a hosted link only when a merchant account is configured. Online booking payment goes to the configured merchant, not a pooled MPGhoomo balance. Platform advertising invoices use a separate payment account."),
        ("Cancellation and refunds","Cancel unpaid reservations through your workspace. Paid cancellations become refund requests; the merchant handles the refund through its payment provider. The system verifies a full refund before releasing reserved inventory. Contact the merchant and operator for disputes. Any merchant-specific conditions, including permitted charges, must be disclosed before purchase. These pages do not set a blanket nonrefundable policy."),
        ("Community and advertising","Reviews and place suggestions are moderated. Advertising invoices do not guarantee impressions, leads, bookings or revenue. Paid advertisements still require editorial approval and publication."),
        ("Support","Use the contact details above for booking problems, privacy requests, content complaints or payment disputes. Nothing in these terms limits non-waivable consumer rights.")]
    body='<section class="g9-panel"><h1>'+e(title)+'</h1>'+details+warning+''.join('<h2>'+e(h)+'</h2><p>'+e(v)+'</p>' for h,v in parts)+'</section>'
    return seo.guide(origin,"/privacy.html" if kind=="privacy" else "/terms.html",title,title,body)
