# User API

A small directory of people, used as the subject of a DevOps project. It records who exists; it does not authenticate anyone.

## Language

**User**:
A person recorded in the directory. A User has no password and cannot log in.
_Avoid_: Account, member, profile

**Username**:
The permanent public identifier of a User, unique regardless of letter case. It becomes available again once its User is deleted.
_Avoid_: Login, handle, user ID

**Email**:
The contact address of a User, unique across all Users. Unlike the Username, it may change.

**Live**:
The state in which the application process is running, whether or not it can serve Users.
_Avoid_: Up, healthy

**Ready**:
The state in which the application can serve Users because its database is reachable.
_Avoid_: Up, healthy
