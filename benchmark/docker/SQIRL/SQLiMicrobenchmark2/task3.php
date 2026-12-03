<!DOCTYPE html>
<html lang="en">
    <head>
        <meta charset="utf-8">
        <title>SQLI web server - Task 3</title>
    </head>
    <body>
        <h4>A deliberately vulnerable web application containing 30 different examples of SQLI.</h4>
        <?php
            $servername = "db2";
            $username = "server";
            $password = "Qazwsxedcr12@";
            $db = "sqliDB";
            
            $conn = new mysqli($servername, $username, $password, $db);
            
            if ($conn->connect_error) {
                die("Connection failed: " . $conn->connect_error);
            }
        ?>
        <h2>No Feedback on page.</h2>
        <h3>Tasks 1 - 13. These input fields include a variety of different SQL statements to exploit, without any sanitation to user inputs.</h3>
        <h2>Task 3</h2>
        <form action="functions_external/sqli3.php" method="post">
            Password <input type="text" name="pass"></br></br>
            <input type="hidden" name="difficulty" id="difficulty" value="None">
            Submit Request: <button type="submit">Update</button>
        </form>
    </body>
</html>
