"""
Fixed UUIDs for Refugee Registry registers.

Every metadata SQL file (register definitions, sections, schemas, tabs,
intake forms) references these exact UUIDs.

Register Map:
- Refugee:             a0000000-0000-0000-0000-000000000002  (REGISTER, master=NULL, mints functional ID)
- IdentityDocument:    a0000000-0000-0000-0000-000000000003  (TABLE, master=Refugee)
- SpecificNeeds:       a0000000-0000-0000-0000-000000000005  (TABLE, master=Refugee)
- ProgrammeEnrolment:  a0000000-0000-0000-0000-000000000010  (TABLE, master=Refugee)
- UASCChild:           a0000000-0000-0000-0000-000000000011  (TABLE, master=Refugee)
"""

REGISTER_IDS = {
    "Refugee": "a0000000-0000-0000-0000-000000000002",
    "IdentityDocument": "a0000000-0000-0000-0000-000000000003",
    "SpecificNeeds": "a0000000-0000-0000-0000-000000000005",
    "ProgrammeEnrolment": "a0000000-0000-0000-0000-000000000010",
    "UASCChild": "a0000000-0000-0000-0000-000000000011",
}
