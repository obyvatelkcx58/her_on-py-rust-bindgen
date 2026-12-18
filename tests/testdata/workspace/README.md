# The workspace of make e2e

A pyinterop workspace as small as one gets: `make e2e` copies it to `target/e2e`, generates the binding of the Python
package [greetings](greetings) there (`pyinterop new greetings ./greetings`) and runs the Rust tests, those of
[crates/greetings-utils](crates/greetings-utils) among them.
